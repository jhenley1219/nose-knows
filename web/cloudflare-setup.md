# Cloudflare Tunnel Setup for BME688 Sniffer

## Prerequisites

1. Cloudflare tunnel already configured on Pi
2. Domain: `pi.nose-knows.com`

## Configuration

### 1. Update Cloudflare Tunnel Config

Edit your cloudflared config (usually at `~/.cloudflared/config.yml` or `/etc/cloudflared/config.yml`):

```yaml
tunnel: <your-tunnel-id>
credentials-file: /path/to/credentials.json

ingress:
  - hostname: pi.nose-knows.com
    service: http://localhost:5000
  - service: http_status:404
```

### 2. Restart Cloudflare Tunnel

```bash
sudo systemctl restart cloudflared
```

Or if running manually:

```bash
cloudflared tunnel run <tunnel-name>
```

### 3. Start Web Server

```bash
cd /home/jhenley/bme688-sniffer
./start-web.sh
```

### 4. Run as System Service (Optional)

Create systemd service file:

```bash
sudo nano /etc/systemd/system/bme688-web.service
```

Add:

```ini
[Unit]
Description=BME688 Sniffer Web Server
After=network.target

[Service]
Type=simple
User=jhenley
WorkingDirectory=/home/jhenley/bme688-sniffer
ExecStart=/home/jhenley/bme688-sniffer/start-web.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable bme688-web
sudo systemctl start bme688-web
```

Check status:

```bash
sudo systemctl status bme688-web
```

### 5. Access

Open in browser: https://pi.nose-knows.com

## Architecture

```
Internet
    |
Cloudflare CDN
    |
Cloudflare Tunnel (encrypted)
    |
Raspberry Pi (localhost:5000)
    |
Flask Server
    ├── /api/* → Flask API (sensor control)
    └── /* → React Frontend (static files)
```

## Security Notes

- HTTPS is handled by Cloudflare
- No ports need to be opened on your router
- All traffic is encrypted end-to-end
- Consider adding Cloudflare Access for authentication

## Troubleshooting

### Server not starting

```bash
# Check logs
sudo journalctl -u bme688-web -f

# Run manually to see errors
cd /home/jhenley/bme688-sniffer
./start-web.sh
```

### Tunnel not connecting

```bash
# Check tunnel status
sudo systemctl status cloudflared

# View tunnel logs
sudo journalctl -u cloudflared -f
```

### Frontend not loading

```bash
# Rebuild frontend
cd /home/jhenley/bme688-sniffer/web/frontend
npm run build
```
