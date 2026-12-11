# Deploying to AWS (EC2 with Docker Compose)

This is the simplest path to a public URL. I wrote these steps but have not run them on a live account, so check each one as you go.

1. Launch an EC2 instance (Ubuntu 24.04, t3.small or larger). In the security group, allow SSH from your IP only and port 8000 (or 80/443 if you add a reverse proxy).
2. Install Docker and the Compose plugin:
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker $USER   # log out and back in afterwards
   ```
3. Get the code and configure it:
   ```bash
   git clone <your-repo-url> rag-assistant && cd rag-assistant
   cp .env.example .env
   nano .env   # set API_KEY, provider settings and keys
   ```
4. Start it: `docker compose up -d --build`
5. Check it: `curl http://<public-ip>:8000/health`

Notes:

- Always set `API_KEY` before exposing the service to the internet.
- Plain HTTP sends your API key unencrypted. For real use, put Caddy or Nginx with a TLS certificate in front, or use an Application Load Balancer.
- Data lives in the `rag_data` Docker volume. Back it up if the documents matter.
- Later improvements: build and push the image to ECR from GitHub Actions, then run it on ECS or App Runner.
