# ISMF hands-on on IBM Z Xplore (manual, about 15 minutes)

ISMF is an ISPF dialog, so it can't run from the GitHub job. Do this after a lab run,
while the `<ID>.TBLAB` data sets still exist.

1. Log on to TSO/ISPF (3270). From the ISPF primary menu open ISMF - on many systems
   it is option **IS** or the command **ISMF** (menus differ by site).
2. **Option 0 (Profile)** - check you are in *user* mode (storage administrators use
   *administrator* mode, which adds storage groups, ACS routines and CDS options).
3. **Option 1 (Data Set)** - generate a list with data set name `'<ID>.TBLAB.**'`.
   Scroll right to see allocated/used space, extents, storage class, management
   class and data class - the same values the REXX monitor printed.
4. In the list, try these line operators on `TBLAB.NORLS` or `TBLAB.SPACE2`:
   `RELEASE` (give back unused space), `HBACKDS`, `HMIGRATE`, `HRECALL`. Refusals
   are normal on a shared system - note the message.
5. Sort the list by space used (the `SORT` command) and by extents - this is how
   candidates for reorganisation are found.
6. **Options 3, 4, 5** - list the management, data and storage classes defined on
   the system and read their attributes (backup versions, migration age, expiry).
7. Screenshot the data set list and one management class for your notes.

<!-- SPDX-License-Identifier: MIT -->
