#!/bin/bash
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
