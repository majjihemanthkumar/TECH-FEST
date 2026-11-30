# NGINX TLS / SSL CERTIFICATES DIRECTORY

This directory is mounted read-only into the Nginx container at `/etc/nginx/ssl:ro`.

## Production Deployment Modes:

### Mode A: Host-Managed TLS Termination (Direct HTTPS on Nginx)
1. Place valid TLS certificate and private key in this directory:
   - Certificate: `nginx/ssl/cert.pem` (fullchain)
   - Private Key: `nginx/ssl/key.pem`
2. Ensure strict permissions on private key: `chmod 600 nginx/ssl/key.pem`
3. Enable the HTTPS server block in `nginx/nginx.conf` (uncomment the 443 block).
4. **NEVER commit certificates, `.pem`, `.crt`, or `.key` files to git.** (Enforced via `.gitignore`).

### Mode B: Trusted Cloud Edge TLS Termination (Recommended for Low-Cost Hosting)
- If terminating TLS at a Cloud Load Balancer (AWS ALB, Cloudflare, Traefik, Caddy, or Kubernetes Ingress):
  - Cloud provider terminates HTTPS and proxies plain HTTP traffic to Nginx on port 80.
  - The load balancer injects `X-Forwarded-Proto: https` and `X-Forwarded-For`.
  - Nginx forwards these headers to FastAPI to enforce HTTPS cookies and secure sessions.
  - In this mode, no certificates are required in `nginx/ssl`.
