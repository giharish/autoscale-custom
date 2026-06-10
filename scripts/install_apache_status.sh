#!/usr/bin/env bash
set -euo pipefail

if command -v dnf >/dev/null 2>&1; then
  sudo dnf install -y httpd
  APACHE_SERVICE=httpd
  STATUS_CONF=/etc/httpd/conf.d/server-status.conf
elif command -v yum >/dev/null 2>&1; then
  sudo yum install -y httpd
  APACHE_SERVICE=httpd
  STATUS_CONF=/etc/httpd/conf.d/server-status.conf
elif command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y apache2
  sudo a2enmod status
  APACHE_SERVICE=apache2
  STATUS_CONF=/etc/apache2/conf-available/server-status.conf
else
  echo "Unsupported package manager. Install Apache HTTPD manually." >&2
  exit 1
fi

sudo tee "$STATUS_CONF" >/dev/null <<'CONF'
<Location "/server-status">
    SetHandler server-status
    Require local
</Location>

ExtendedStatus On
CONF

if [[ "$APACHE_SERVICE" == "apache2" ]]; then
  sudo a2enconf server-status
fi

sudo systemctl enable "$APACHE_SERVICE"
sudo systemctl restart "$APACHE_SERVICE"

echo "Apache status endpoint enabled at http://127.0.0.1/server-status?auto"
