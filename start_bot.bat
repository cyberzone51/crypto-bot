@echo off
title Crypto Trading Bot
color 0A
echo ========================================
echo   CRYPTO TRADING BOT
echo ========================================
echo.
echo Starting bot...
cd /d "%~dp0"
python bot.py
pause
