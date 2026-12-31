@echo off
rem SPDX-License-Identifier: MIT
title Treasure Beach Storage Lab - erase
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\erase-lab.ps1"
