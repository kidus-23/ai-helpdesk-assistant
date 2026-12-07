#!/usr/bin/env bash
# Oracle Cloud Always Free ARM instance (Ubuntu 24.04, 2 OCPU / 12 GB total).
# Runs the whole stack at $0/month with no sleep timeout.
set -euo pipefail

sudo apt-get update
sudo apt-get install -y docker.io docker-compose-plugin git curl
sudo usermod -aG docker "$USER"

git clone https://github.com/kidus-23/ai-helpdesk-assistant.git
cd ai-helpdesk-assistant
cp .env.example .env

echo "Edit .env before starting:"
echo "  APP_ENV=development (prototype only)"
echo "  DATABASE_URL=postgresql+psycopg://helpdesk:<password>@postgres:5432/helpdesk"
echo "  POSTGRES_PASSWORD=<same password>"
echo "  NEXT_PUBLIC_API_BASE_URL=http://<vm-public-ip>:8000"
echo "Then run: newgrp docker && docker compose up -d --build"

# Optional local model (requires ~2 GB free disk):
#   docker compose --profile local-llm up -d
#   docker exec -it <ollama-container> ollama pull qwen2.5:0.5b
