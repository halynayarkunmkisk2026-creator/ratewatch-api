# Розгортання на Ubuntu Server

Передумова: DNS-запис `A` для `api.halyna-yarkun.politechlinux` вказує на IP сервера.

```bash
sudo apt update && sudo apt install -y python3-venv nginx certbot python3-certbot-nginx git
sudo git clone <URL репозиторію> /opt/ratewatch && cd /opt/ratewatch
sudo python3 -m venv .venv && sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env && sudo nano .env        # задайте ADMIN_API_KEY
sudo chown -R www-data:www-data /opt/ratewatch

sudo cp deploy/ratewatch.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now ratewatch

sudo cp deploy/nginx-ratewatch.conf /etc/nginx/sites-available/ratewatch
sudo ln -s /etc/nginx/sites-available/ratewatch /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

sudo certbot --nginx -d api.halyna-yarkun.politechlinux   # HTTPS + редирект з HTTP
```

Перевірка:
```bash
curl https://api.halyna-yarkun.politechlinux/health
curl https://api.halyna-yarkun.politechlinux/version
curl -i https://api.halyna-yarkun.politechlinux/api/rates          # 401
```
Оновлення: `git pull && sudo systemctl restart ratewatch` (git-хеш у /version оновиться сам).
