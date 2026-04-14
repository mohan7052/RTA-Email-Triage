# Deployment Guide - RTA Email Triage System

## Table of Contents
1. [Development Setup](#development-setup)
2. [Docker Deployment](#docker-deployment)
3. [Production Deployment](#production-deployment)
4. [Monitoring & Logging](#monitoring--logging)
5. [Scaling Considerations](#scaling-considerations)
6. [Backup & Recovery](#backup--recovery)

---

## Development Setup

### Local Development

```bash
# Clone repository
cd RTA-Email-Triage

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add OPENAI_API_KEY

# Run setup validation
python setup.py

# Load compliance documents and test
python tests/test_triage_system.py

# Start development server
python main.py
```

Server will be available at: `http://localhost:8000`

---

## Docker Deployment

### Using Docker Compose (Recommended)

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  rta-triage:
    build: .
    container_name: rta-triage-api
    ports:
      - "8000:8000"
    environment:
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      LOG_LEVEL: INFO
      ENABLE_RAG_STRICT_MODE: "true"
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/triage/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

Create `Dockerfile`:

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create directories
RUN mkdir -p logs data/vector_store data/compliance_docs

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/triage/health || exit 1

# Run application
CMD ["python", "main.py"]
```

### Run with Docker Compose

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f rta-triage

# Stop
docker-compose down

# Rebuild after code changes
docker-compose up -d --build
```

---

## Production Deployment

### Option 1: AWS EC2 with Gunicorn

1. **Launch EC2 Instance**
   ```bash
   # Ubuntu 22.04 LTS recommended
   # t3.medium or larger (2GB RAM, 2 vCPUs)
   ```

2. **Setup System**
   ```bash
   ssh -i key.pem ubuntu@instance.ip
   
   # Update system
   sudo apt-get update && sudo apt-get upgrade -y
   
   # Install dependencies
   sudo apt-get install -y python3.10 python3-pip git curl nginx supervisor
   ```

3. **Clone and Setup Application**
   ```bash
   cd /home/ubuntu
   git clone <repo-url> rta-email-triage
   cd rta-email-triage
   
   # Setup Python environment
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   
   # Configure
   cp .env.example .env
   nano .env  # Add API keys
   
   # Run setup validation
   python setup.py
   ```

4. **Setup Supervisor**
   
   Create `/etc/supervisor/conf.d/rta-triage.conf`:
   ```ini
   [program:rta-triage]
   directory=/home/ubuntu/rta-email-triage
   command=/home/ubuntu/rta-email-triage/venv/bin/gunicorn \
     -w 4 \
     -k uvicorn.workers.UvicornWorker \
     -b 0.0.0.0:8000 \
     src.api.app:app
   user=ubuntu
   autostart=true
   autorestart=true
   stderr_logfile=/var/log/rta-triage.err.log
   stdout_logfile=/var/log/rta-triage.out.log
   environment=PATH="/home/ubuntu/rta-email-triage/venv/bin"
   ```
   
   ```bash
   sudo supervisorctl reread
   sudo supervisorctl update
   sudo supervisorctl start rta-triage
   ```

5. **Setup Nginx Reverse Proxy**
   
   Create `/etc/nginx/sites-available/rta-triage`:
   ```nginx
   upstream rta_api {
       server 127.0.0.1:8000;
   }
   
   server {
       listen 80;
       server_name api.rta.example.com;
       
       # Redirect HTTP to HTTPS
       return 301 https://$server_name$request_uri;
   }
   
   server {
       listen 443 ssl;
       server_name api.rta.example.com;
       
       ssl_certificate /etc/ssl/certs/cert.pem;
       ssl_certificate_key /etc/ssl/private/key.pem;
       
       client_max_body_size 50M;
       
       location / {
           proxy_pass http://rta_api;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
           proxy_redirect off;
           
           # Timeouts for LLM calls
           proxy_connect_timeout 60s;
           proxy_send_timeout 120s;
           proxy_read_timeout 120s;
       }
   }
   ```
   
   ```bash
   sudo ln -s /etc/nginx/sites-available/rta-triage /etc/nginx/sites-enabled/
   sudo nginx -t
   sudo systemctl restart nginx
   ```

### Option 2: Azure Container Instances

```bash
# Build and push to ACR
az acr build --registry myregistry --image rta-triage:latest .

# Deploy to ACI
az container create \
  --resource-group mygroup \
  --name rta-triage-api \
  --image myregistry.azurecr.io/rta-triage:latest \
  --cpu 2 \
  --memory 2 \
  --port 8000 \
  --environment-variables \
    OPENAI_API_KEY=$OPENAI_API_KEY \
    LOG_LEVEL=INFO
```

### Option 3: Kubernetes Deployment

Create `k8s-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rta-triage-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: rta-triage
  template:
    metadata:
      labels:
        app: rta-triage
    spec:
      containers:
      - name: api
        image: myregistry.azurecr.io/rta-triage:latest
        ports:
        - containerPort: 8000
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: openai-secret
              key: api-key
        - name: LOG_LEVEL
          value: "INFO"
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /api/triage/health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /api/triage/health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: rta-triage-service
spec:
  type: LoadBalancer
  ports:
  - port: 80
    targetPort: 8000
  selector:
    app: rta-triage
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: rta-triage-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: rta-triage-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

Deploy:
```bash
kubectl create secret generic openai-secret --from-literal=api-key=$OPENAI_API_KEY
kubectl apply -f k8s-deployment.yaml
```

---

## Monitoring & Logging

### Log Monitoring

```bash
# View logs
tail -f logs/triage_system.log

# Filter by level
grep ERROR logs/triage_system.log
grep "ESCALATION" logs/triage_system.log

# Daily log rotation (configure in config.py)
# Automatic rotation at 10MB per file
```

### Application Metrics

Monitor these metrics:

```
- Total emails processed: /api/triage/stats
- Vector DB size and health: /api/triage/health
- Average processing time: check logs
- Error rate: application logs
- API response time: application metrics
```

### Health Checks

```bash
# Regular health check
curl http://localhost:8000/api/triage/health

# Expected response:
# {
#   "status": "healthy",
#   "vector_db": {"total_vectors": 150, "documents": 5}
# }
```

### Alert Setup (Recommended)

Set up alerts for:
- Service down / unhealthy
- Error rate > 5%
- Processing time > 10 seconds
- Vector DB empty
- API key expired

---

## Scaling Considerations

### Capacity Planning

For **500-600 emails/day**:
- Processing time: ~2-3 sec/email
- Peak load: ~100 emails/hour
- Required resources: 2 CPU, 2GB RAM

### Load Balancing

```nginx
# Multiple instances
upstream rta_api {
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
    server 127.0.0.1:8003;
}
```

### Database Selection

For production, replace SQLite:

**Option 1: PostgreSQL** (Recommended)
```bash
# Setup PostgreSQL
sudo apt-get install postgresql

# Create database
createdb rta_triage

# Update connection string in config.py
DATABASE_URL=postgresql://user:password@localhost/rta_triage
```

**Option 2: Azure Cosmos DB**
```bash
# More scalable for high volume
```

### Caching

Add Redis caching for embeddings:

```python
# In rag.py
REDIS_HOST = "localhost"
REDIS_PORT = 6379

# Cache embeddings to avoid recomputation
```

---

## Backup & Recovery

### Backup Strategy

```bash
# Daily backup script
#!/bin/bash
BACKUP_DIR="/backups/rta-triage"
mkdir -p $BACKUP_DIR

# Backup data
tar -czf $BACKUP_DIR/data-$(date +%Y%m%d).tar.gz data/

# Backup database
pg_dump rta_triage | gzip > $BACKUP_DIR/db-$(date +%Y%m%d).sql.gz

# Keep last 30 days
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete
```

### Recovery

```bash
# Restore data
tar -xzf backups/data-20240414.tar.gz

# Restore database
gunzip -c backups/db-20240414.sql.gz | psql rta_triage
```

---

## Performance Optimization

### API Response Time Optimization

```python
# In config.py
BATCH_SIZE=5              # Process 5 emails in parallel
TOP_K_DOCUMENTS=2         # Retrieve only top 2 docs (faster)
CHUNK_SIZE=300            # Smaller chunks (faster search)
```

### Database Optimization

```sql
-- Create indexes
CREATE INDEX idx_email_classification ON emails(classification);
CREATE INDEX idx_processed_date ON emails(processed_at DESC);
```

---

## Security Considerations

### API Security

```python
# In app.py - Add authentication
from fastapi.security import HTTPBearer, HTTPAuthCredential

security = HTTPBearer()

@router.post("/process-email")
async def process_email(email: RawEmail, credentials: HTTPAuthCredential = Depends(security)):
    # Verify token
    if not verify_token(credentials.credentials):
        raise HTTPException(status_code=401, detail="Unauthorized")
    ...
```

### Data Security

- [ ] Encrypt sensitive data in database
- [ ] Mask API keys in logs
- [ ] Use HTTPS/TLS for all communications
- [ ] Implement rate limiting
- [ ] Audit all data access

### Compliance

- [ ] Maintain audit logs for 2+ years
- [ ] Implement data retention policies
- [ ] Regular security audits
- [ ] Encrypt backups
- [ ] GDPR/data protection compliance

---

## Troubleshooting

### Common Issues

**Issue**: "Connection refused" to API
```
Solution: Check if service is running
sudo supervisorctl status rta-triage

Restart if needed:
sudo supervisorctl restart rta-triage
```

**Issue**: "Out of memory" errors
```
Solution: Reduce batch size or vector DB size
Edit config.py:
BATCH_SIZE=2
TOP_K_DOCUMENTS=2
```

**Issue**: Slow response times
```
Solution: Check OpenAI API rate limits
Add caching for embeddings
Reduce email body length
```

---

## Monitoring Dashboard (Optional)

Integrate with monitoring tools:

```
- Prometheus metrics: /metrics
- Grafana dashboards
- Application Insights (Azure)
- CloudWatch (AWS)
```

---

## Support

For deployment issues:
- Check logs: `logs/triage_system.log`
- Run health check: `curl http://localhost:8000/api/triage/health`
- Review configuration: `.env`

---

**Production Ready** ✓
