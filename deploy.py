"""
Deploy Crypto Bot to Cloud Server
"""
import os

RAILWAY_TOML = """
[build]
builder = "nixpacks"

[deploy]
startCommand = "python bot.py"
restartPolicyType = "on_failure"
restartPolicyMaxRetries = 10
"""

RENDER_YAML = """
services:
  - type: worker
    name: crypto-bot
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: python bot.py
    envVars:
      - key: PYTHON_VERSION
        value: 3.11.0
"""

PROCFILE = "worker: python bot.py"

REQUIREMENTS = """ccxt>=4.0.0
pandas>=2.0.0
numpy>=1.24.0
requests>=2.28.0
python-dotenv>=1.0.0
"""

VPS_SCRIPT = """#!/bin/bash
echo "Installing Crypto Bot..."
apt update && apt upgrade -y
apt install -y python3 python3-pip python3-venv
mkdir -p /opt/crypto-bot
cd /opt/crypto-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cat > /etc/systemd/system/crypto-bot.service << 'EOF'
[Unit]
Description=Crypto Trading Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/crypto-bot
ExecStart=/opt/crypto-bot/venv/bin/python bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable crypto-bot
systemctl start crypto-bot
echo "Done! Bot is running."
"""

DOCKERFILE = """FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "bot.py"]
"""


def create_files():
    base = "D:/Download/MiMo-Code-main/crypto-bot"

    files = {
        "railway.toml": RAILWAY_TOML,
        "render.yaml": RENDER_YAML,
        "Procfile": PROCFILE,
        "requirements.txt": REQUIREMENTS,
        "Dockerfile": DOCKERFILE,
        "install_vps.sh": VPS_SCRIPT
    }

    for name, content in files.items():
        with open(os.path.join(base, name), "w", encoding="utf-8") as f:
            f.write(content)

    print("All deploy files created!")


if __name__ == "__main__":
    create_files()
