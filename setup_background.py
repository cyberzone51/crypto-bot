"""
Crypto Bot - Windows Service (runs in background)
"""
import subprocess
import sys
import os
import time
from pathlib import Path

def install_as_startup():
    """Add bot to Windows startup"""
    bot_path = os.path.abspath("bot.py")
    python_path = sys.executable

    # Create VBS script for silent startup
    vbs_content = f'''
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run """{python_path}"" ""{bot_path}""", 0, False
'''

    startup_path = os.path.join(os.environ['APPDATA'],
        r'Microsoft\Windows\Start Menu\Programs\Startup\crypto_bot.vbs')

    with open(startup_path, 'w') as f:
        f.write(vbs_content)

    print(f"✅ Bot added to startup: {startup_path}")
    print("Bot will start automatically when Windows boots")

def create_bat_launcher():
    """Create .bat file to run bot"""
    bat_content = f'''@echo off
title Crypto Trading Bot
echo Starting Crypto Bot...
cd /d "{os.path.abspath('.')}"
"{sys.executable}" bot.py
pause
'''

    bat_path = "start_bot.bat"
    with open(bat_path, 'w') as f:
        f.write(bat_content)

    print(f"✅ Created: {bat_path}")
    print("Double-click to start bot")

def run_detached():
    """Run bot in background"""
    bot_path = os.path.abspath("bot.py")
    python_path = sys.executable

    # Start process detached
    subprocess.Popen(
        [python_path, bot_path],
        creationflags=subprocess.CREATE_NO_WINDOW,
        close_fds=True,
        cwd=os.path.abspath('.')
    )

    print("✅ Bot started in background!")
    print("It will continue running even if you close VS Code")

if __name__ == "__main__":
    print("=" * 50)
    print("  CRYPTO BOT - Background Setup")
    print("=" * 50)
    print()
    print("1. Run in background (now)")
    print("2. Add to Windows startup")
    print("3. Create launcher .bat")
    print()

    choice = input("Select (1-3): ")

    if choice == '1':
        run_detached()
    elif choice == '2':
        install_as_startup()
    elif choice == '3':
        create_bat_launcher()
    else:
        print("Invalid choice")
