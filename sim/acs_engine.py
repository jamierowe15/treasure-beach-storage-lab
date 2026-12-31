# SPDX-License-Identifier: MIT
"""A small interpreter for the SMS ACS routine language.

Supports the parts of ACS used by most shops' routines:
  PROC <n> <var> ... END
  FILTLIST name INCLUDE(...) EXCLUDE(...)
  SELECT / SELECT (&VAR)  WHEN (...) stmt ... OTHERWISE stmt  END
  IF cond THEN stmt [ELSE stmt]      DO ... END
  SET &STORCLAS = 'X'   (STORGRP may get a list: 'A','B')
  WRITE 'message'      EXIT [CODE(n)]
  Conditions: = EQ NE ^= < > <= >= GT LT GE LE, AND && | OR ||, parentheses,
  comparisons against literals, numbers, lists ('A','B') and FILTLISTs.
  Data set name masks: % one char, * within a qualifier, ** any qualifiers.
"""
import re

TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)|
    (?P<comment>/\*.*?\*/)|
    (?P<str>'(?:[^']|'')*')|
    (?P<var>&[A-Z0-9_]+)|
    (?P<num>\d+(?:KB|MB|GB|TB)?)\b|
    (?P<op>\^=|<=|>=|&&|\|\||=|<|>|\(|\)|,)|
    (?P<word>[A-Z0-9_$#@.*%]+)
""", re.VERBOSE | re.DOTALL | re.IGNORECASE)

KEYWORDS = {"PROC", "END", "FILTLIST", "INCLUDE", "EXCLUDE", "SELECT", "WHEN", "OTHERWISE",
            "IF", "THEN", "ELSE", "DO", "SET", "WRITE", "EXIT", "CODE", "AND", "OR",
            "EQ", "NE", "GT", "LT", "GE", "LE", "NOT"}
UNITS = {"KB": 1, "MB": 1024, "GB": 1024 ** 2, "TB": 1024 ** 3}


class AcsError(Exception):
    pass


class ExitRoutine(Exception):
    def __init__(self, code):
        self.code = code


def tokenize(src):
    toks, pos = [], 0
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m:
            raise AcsError(f"cannot read ACS source near: {src[pos:pos+20]!r}")
        pos = m.end()
        kind = m.lastgroup
        if kind in ("ws", "comment"):
            continue
        val = m.group(kind)
        if kind == "str":
            toks.append(("str", val[1:-1].replace("''", "'")))
        elif kind == "num":
            toks.append(("num", val.upper()))
        elif kind == "var":
            toks.append(("var", val.upper()))
        elif kind == "op":
            toks.append(("op", val))
        else:
            w = val.upper()
            toks.append(("kw" if w in KEYWORDS else "word", w))
    return toks


def mask_to_regex(mask):
    """DSN/value mask -> regex. ** = any qualifiers, * = within one qualifier, % = one char."""
    out, i = "", 0
    while i < len(mask):
        if mask.startswith(".**", i) and i + 3 == len(mask):
            out += r"(\..*)?"
            i += 3
        elif mask.startswith("**.", i):
            out += r"([^.]+\.)*"
            i += 3
        elif mask.startswith("**", i):
            out += r".*"
            i += 2
        elif mask[i] == "*":
            out += r"[^.]*"
            i += 1
        elif mask[i] == "%":
            out += r"[^.]"
            i += 1
        else:
            out += re.escape(mask[i])
            i += 1
    return re.compile("^" + out + "$")


def num_value(v):
    v = str(v).upper()
    for u, mult in UNITS.items():
        if v.endswith(u):
            return int(v[:-len(u)]) * mult
    return int(v)


class Routine:
    def __init__(self, src):
        self.toks = tokenize(src)
        self.i = 0
        self.filtlists = {}
        self.var = None
        self._parse()

    # ---------------------------------------------------------------- parsing
    def peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else ("eof", None)

    def take(self, kind=None, val=None):
        t = self.peek()
        if (kind and t[0] != kind) or (val and t[1] != val):
            raise AcsError(f"expected {val or kind}, found {t[1]!r}")
        self.i += 1
        return t

    def _parse(self):
        self.take("kw", "PROC")
        if self.peek()[0] == "num":
            self.take()
        self.var = self.take()[1].lstrip("&")
        body = []
        while self.peek() != ("kw", "END"):
            if self.peek()[0] == "eof":
                raise AcsError("missing END")
            if self.peek() == ("kw", "FILTLIST"):
                self._filtlist()
            else:
                body.append(self._stmt())
        self.take("kw", "END")
        self.body = body

    def _is_final_end(self):
        return self.i == len(self.toks) - 1

    def _values(self):
        vals = []
        self.take("op", "(")
        while self.peek() != ("op", ")"):
            t = self.take()
            if t[0] != "op":
                vals.append(t[1])
        self.take("op", ")")
        return vals

    def _filtlist(self):
        self.take("kw", "FILTLIST")
        name = self.take()[1]
        inc, exc = [], []
        while self.peek() in (("kw", "INCLUDE"), ("kw", "EXCLUDE")):
            which = self.take()[1]
            (inc if which == "INCLUDE" else exc).extend(self._values())
        self.filtlists[name] = (inc, exc)

    def _stmt(self):
        t = self.peek()
        if t == ("kw", "SET"):
            self.take()
            var = self.take("var")[1]
            self.take("op", "=")
            vals = [self._operand()]
            while self.peek() == ("op", ","):
                self.take()
                vals.append(self._operand())
            return ("set", var, vals)
        if t == ("kw", "WRITE"):
            self.take()
            parts = [self._operand()]
            while self.peek()[0] in ("str", "var"):
                parts.append(self._operand())
            return ("write", parts)
        if t == ("kw", "EXIT"):
            self.take()
            code = 0
            if self.peek() == ("kw", "CODE"):
                self.take()
                self.take("op", "(")
                code = int(self.take("num")[1])
                self.take("op", ")")
            return ("exit", code)
        if t == ("kw", "DO"):
            self.take()
            body = []
            while self.peek() != ("kw", "END"):
                body.append(self._stmt())
            self.take("kw", "END")
            return ("do", body)
        if t == ("kw", "IF"):
            self.take()
            cond = self._cond()
            self.take("kw", "THEN")
            then = self._stmt()
            other = None
            if self.peek() == ("kw", "ELSE"):
                self.take()
                other = self._stmt()
            return ("if", cond, then, other)
        if t == ("kw", "SELECT"):
            self.take()
            subj = None
            if self.peek() == ("op", "("):
                self.take()
                subj = self.take("var")[1]
                self.take("op", ")")
            whens, other = [], None
            while self.peek() != ("kw", "END"):
                if self.peek() == ("kw", "WHEN"):
                    self.take()
                    if subj:
                        self.take("op", "(")
                        vals = []
                        while self.peek() != ("op", ")"):
                            tt = self.take()
                            if tt[0] != "op":
                                vals.append(tt)
                        self.take("op", ")")
                        cond = ("cmp", ("var", subj), "=", ("list", vals))
                    else:
                        cond = self._cond()
                    whens.append((cond, self._stmt()))
                elif self.peek() == ("kw", "OTHERWISE"):
                    self.take()
                    other = self._stmt()
                else:
                    raise AcsError(f"unexpected {self.peek()[1]!r} in SELECT")
            self.take("kw", "END")
            return ("select", whens, other)
        raise AcsError(f"unexpected {t[1]!r}")

    def _operand(self):
        t = self.take()
        if t[0] in ("str", "num", "var", "word"):
            return t
        raise AcsError(f"bad operand {t[1]!r}")

    def _cond(self):
        left = self._cond_and()
        while self.peek() in (("op", "|"), ("op", "||"), ("kw", "OR")):
            self.take()
            left = ("or", left, self._cond_and())
        return left

    def _cond_and(self):
        left = self._cond_atom()
        while self.peek() in (("op", "&&"), ("kw", "AND")):
            self.take()
            left = ("and", left, self._cond_atom())
        return left

    def _cond_atom(self):
        if self.peek() == ("op", "(") and self.peek(1)[0] == "var":
            self.take()
            c = self._cond()
            self.take("op", ")")
            return c
        left = self.take("var")
        op = self.take()[1]
        op = {"EQ": "=", "NE": "^=", "GT": ">", "LT": "<", "GE": ">=", "LE": "<="}.get(op, op)
        if self.peek() == ("op", "("):
            self.take()
            vals = []
            while self.peek() != ("op", ")"):
                tt = self.take()
                if tt[0] != "op":
                    vals.append(tt)
            self.take("op", ")")
            right = ("list", vals)
        else:
            right = self._operand()
            if self.peek() == ("op", ","):
                vals = [right]
                while self.peek() == ("op", ","):
                    self.take()
                    vals.append(self._operand())
                right = ("list", vals)
        return ("cmp", left, op, right)

    # ---------------------------------------------------------------- running
    def run(self, env):
        """env: dict of read-only variables, e.g. {'DSN': 'PROD.PAY.MASTER', 'SIZE': 500}.
        Returns (result, messages, exit_code). result is a string or list (STORGRP)."""
        self.env = {k.upper().lstrip("&"): v for k, v in env.items()}
        if "DSN" in self.env:
            q = str(self.env["DSN"]).split(".")
            self.env.setdefault("HLQ", q[0])
            self.env.setdefault("LLQ", q[-1])
            self.env.setdefault("NQUAL", len(q))
        self.result, self.msgs = None, []
        code = 0
        try:
            for s in self.body:
                self._exec(s)
        except ExitRoutine as e:
            code = e.code
        return self.result, self.msgs, code

    def _val(self, t):
        kind, v = t
        if kind == "var":
            return self.env.get(v.lstrip("&"), "")
        return v

    def _exec(self, s):
        k = s[0]
        if k == "set":
            if s[1].lstrip("&") != self.var:
                raise AcsError(f"routine {self.var} cannot set {s[1]}")
            vals = [self._val(v) for v in s[2]]
            self.result = vals if len(vals) > 1 or self.var == "STORGRP" else vals[0]
        elif k == "write":
            self.msgs.append("".join(str(self._val(p)) for p in s[1]))
        elif k == "exit":
            raise ExitRoutine(s[1])
        elif k == "do":
            for x in s[1]:
                self._exec(x)
        elif k == "if":
            if self._test(s[1]):
                self._exec(s[2])
            elif s[3]:
                self._exec(s[3])
        elif k == "select":
            for cond, stmt in s[1]:
                if self._test(cond):
                    self._exec(stmt)
                    return
            if s[2]:
                self._exec(s[2])

    def _match_one(self, value, pattern):
        value = str(value).upper()
        if pattern in self.filtlists:
            inc, exc = self.filtlists[pattern]
            return any(self._match_one(value, p) for p in inc) and \
                not any(self._match_one(value, p) for p in exc)
        return bool(mask_to_regex(str(pattern).upper()).match(value))

    def _test(self, c):
        k = c[0]
        if k == "and":
            return self._test(c[1]) and self._test(c[2])
        if k == "or":
            return self._test(c[1]) or self._test(c[2])
        _, left, op, right = c
        lv = self._val(left)
        rights = right[1] if right[0] == "list" else [right]
        if op in ("=", "^="):
            hit = False
            for r in rights:
                if r[0] == "var" and r[1].lstrip("&") in self.filtlists:
                    hit = self._match_one(lv, r[1].lstrip("&"))
                    if hit:
                        break
                    continue
                rv = r[1] if r[0] in ("word", "str") else self._val(r)
                if r[0] == "num" or isinstance(lv, (int, float)):
                    try:
                        hit = num_value(lv) == num_value(rv)
                    except ValueError:
                        hit = str(lv).upper() == str(rv).upper()
                else:
                    hit = self._match_one(lv, str(rv).upper())
                if hit:
                    break
            return hit if op == "=" else not hit
        rv = self._val(rights[0])
        a, b = num_value(lv), num_value(rv)
        return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
