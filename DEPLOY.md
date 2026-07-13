# Deploy Bot to Cloud (24/7)

## Самый простой способ: Railway (Бесплатно)

### Шаг 1: Зарегистрируйтесь
1. Зайдите на https://railway.app
2. Войдите через GitHub

### Шаг 2: Загрузите код
1. Создайте репозиторий на GitHub
2. Загрузите папку `crypto-bot` в репозиторий
3. В Railway нажмите "New Project" → "Deploy from GitHub"

### Шаг 3: Добавьте переменные
В Railway зайдите в Variables и добавьте:
```
TELEGRAM_BOT_TOKEN=8653734078:AAHlh0VyQ90mlIGZ642dq1ClwHLw71FD2vM
TELEGRAM_CHAT_ID=1633320400
BYBIT_API_KEY=lLMD7YumTLu7tJBWNZ
BYBIT_API_SECRET=f4wAfDKUqy8LU9hTlkUZH8Qwz3phEYo94anD
```

### Шаг 4: Готово!
Бот запустится и будет работать 24/7 даже когда компьютер выключен.

---

## Другие варианты

### Render (Бесплатно)
1. https://render.com
2. New → Background Worker
3. Подключите GitHub репозиторий
4. Build: `pip install -r requirements.txt`
5. Start: `python bot.py`

### Fly.io (Бесплатно)
```bash
curl -L https://fly.io/install.sh | sh
fly auth login
fly launch
fly deploy
```

### VPS ($5/мес)
1. Купите VPS (DigitalOcean, Hetzner, etc.)
2. Подключитесь по SSH
3. Запустите:
```bash
bash install_vps.sh
```

---

## Сравнение

| Сервис | Цена | Простота | 24/7 |
|--------|------|----------|------|
| Railway | Бесплатно | ⭐⭐⭐ | ✅ |
| Render | Бесплатно | ⭐⭐⭐ | ✅ |
| Fly.io | Бесплатно | ⭐⭐ | ✅ |
| VPS | $5/мес | ⭐ | ✅ |

---

**Рекомендую Railway** - самый простой, бесплатно, работает 24/7.
