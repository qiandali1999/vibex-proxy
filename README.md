# VibeX OpenAI 兼容代理

🚀 在 Linux 服务器上部署 VibeX 的 OpenAI 兼容 API 代理，轻松在任何工具中使用 VibeX 的免费 LLM。

[English](#english) | [中文](#中文)

## 中文

### ✨ 功能

- ✅ **OpenAI 完全兼容** - 支持所有 OpenAI 工具和 SDK
- ✅ **一键部署** - 自动化脚本处理所有配置
- ✅ **生产就绪** - 包含日志、监控、错误处理
- ✅ **多启动方式** - 支持 systemd、supervisor、nohup
- ✅ **流式响应** - 完整支持 Server-Sent Events
- ✅ **健康检查** - 内置监控和统计端点

### 🎯 使用场景

- 在 VS Code Cline 中使用 VibeX 的 LLM
- 在 ChatGPT 客户端中使用 VibeX
- 在任何支持 OpenAI API 的工具中使用
- 利用 VibeX 提供的免费 token

### 🚀 快速开始

#### 一键部署 (推荐)

```bash
curl -fsSL https://raw.githubusercontent.com/qiandali1999/vibex-proxy/main/install.sh | bash
```

或本地部署：

```bash
git clone https://github.com/qiandali1999/vibex-proxy.git
cd vibex-proxy
chmod +x install.sh
./install.sh
```

#### 手动部署

```bash
# 1. 克隆仓库
git clone https://github.com/qiandali1999/vibex-proxy.git
cd vibex-proxy

# 2. 安装依赖
pip3 install fastapi uvicorn python-dotenv httpx

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 RunningHub token 信息

# 4. 启动服务
python3 vibex-openai-proxy-prod.py
```

### 📋 获取认证信息

1. 打开 VibeX 网页: https://vibex.runninghub.cn
2. F12 打开开发者工具
3. 任意发送消息
4. Network 标签页中查看任何请求的 Headers
5. 复制以下信息到 `.env`:
   - `rh-token`
   - `userid` (RH_USER_ID)
   - `username` (RH_USERNAME)
   - `x-tenant-id` (RH_TENANT_ID)

### 🔧 配置

编辑 `.env` 文件：

```env
# RunningHub 认证信息
RH_TOKEN=你的token
RH_USER_ID=你的user_id
RH_USERNAME=你的username
RH_TENANT_ID=你的tenant_id

# 服务器配置
LISTEN_HOST=0.0.0.0
LISTEN_PORT=8000
WORKERS=4
```

### 📡 API 端点

部署后可用的端点：

```
POST   /v1/chat/completions      # OpenAI 兼容聊天完成
GET    /v1/models               # 列出可用模型
GET    /health                  # 健康检查
GET    /stats                   # 服务器统计
GET    /docs                    # API 文档 (Swagger)
```

### 💻 使用示例

#### curl

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Free-DSV4.1 Flash",
    "messages": [
      {"role": "user", "content": "你好"}
    ]
  }'
```

#### Python

```python
from openai import OpenAI

client = OpenAI(
    api_key="fake-key",
    base_url="http://localhost:8000/v1/"
)

response = client.chat.completions.create(
    model="Free-DSV4.1 Flash",
    messages=[
        {"role": "user", "content": "你好"}
    ]
)

print(response.choices[0].message.content)
```

#### JavaScript

```javascript
const OpenAI = require("openai");

const client = new OpenAI({
  apiKey: "fake-key",
  baseURL: "http://localhost:8000/v1/",
});

const response = await client.chat.completions.create({
  model: "Free-DSV4.1 Flash",
  messages: [
    { role: "user", content: "你好" }
  ],
});

console.log(response.choices[0].message.content);
```

### 🔧 管理命令

#### systemd

```bash
# 查看状态
sudo systemctl status vibex-proxy

# 启动/停止/重启
sudo systemctl start vibex-proxy
sudo systemctl stop vibex-proxy
sudo systemctl restart vibex-proxy

# 查看日志
sudo journalctl -u vibex-proxy -f
```

#### supervisor

```bash
# 查看状态
sudo supervisorctl status vibex-proxy

# 启动/停止/重启
sudo supervisorctl start vibex-proxy
sudo supervisorctl stop vibex-proxy
sudo supervisorctl restart vibex-proxy

# 查看日志
tail -f /var/log/vibex/vibex.log
```

#### nohup

```bash
# 查看进程
ps aux | grep vibex-openai-proxy

# 停止服务
pkill -f vibex-openai-proxy-prod.py

# 查看日志
tail -f /var/log/vibex/vibex.log
```

### 🌐 配置反向代理 (Nginx)

```nginx
upstream vibex {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://vibex;
        proxy_set_header Host $host;
        proxy_buffering off;
    }
}
```

### ⚠️ 重要事项

1. **浏览器必须保持打开** - VibeX 网页要一直开着，WebSocket 连接才能工作
2. **定期更新 Token** - Token 有有效期（通常几小时或几天），收到 403 时需要重新获取
3. **监控日志** - 定期检查 `/var/log/vibex/vibex.log` 发现问题
4. **安全部署** - 生产环境建议使用 Nginx 反向代理 + HTTPS

### 🆘 故障排除

#### "连接被拒绝"

```bash
# 检查服务是否运行
sudo systemctl status vibex-proxy

# 检查端口是否监听
sudo netstat -tlnp | grep 8000
```

#### "Token 过期 (403 错误)"

重新获取 token 并更新 `.env`:

```bash
nano /opt/vibex-proxy/.env
sudo systemctl restart vibex-proxy
```

#### "No module named 'fastapi'"

```bash
pip3 install --upgrade fastapi uvicorn python-dotenv
```

#### "Permission denied"

```bash
chmod +x /opt/vibex-proxy/vibex-openai-proxy-prod.py
sudo chown -R $USER:$USER /opt/vibex-proxy
```

### 📚 文档

- [完整部署指南](./LINUX-DEPLOYMENT.md)
- [快速部署 (10分钟)](./QUICK-DEPLOY.md)
- [快速开始 (5分钟)](./QUICKSTART.md)

### 📝 许可证

MIT License - 详见 [LICENSE](./LICENSE)

### 🤝 贡献

欢迎 Issue 和 PR！

---

## English

### ✨ Features

- ✅ **OpenAI Compatible** - Works with all OpenAI tools and SDKs
- ✅ **One-Click Deploy** - Automated setup script handles everything
- ✅ **Production Ready** - Includes logging, monitoring, error handling
- ✅ **Multiple Startup Methods** - Support systemd, supervisor, nohup
- ✅ **Stream Support** - Full Server-Sent Events support
- ✅ **Health Checks** - Built-in monitoring and stats endpoints

### 🎯 Use Cases

- Use VibeX LLM in VS Code Cline
- Use VibeX in ChatGPT clients
- Use VibeX in any tool supporting OpenAI API
- Leverage VibeX's free token allowance

### 🚀 Quick Start

#### One-Click Deploy (Recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/qiandali1999/vibex-proxy/main/install.sh | bash
```

Or locally:

```bash
git clone https://github.com/qiandali1999/vibex-proxy.git
cd vibex-proxy
chmod +x install.sh
./install.sh
```

#### Manual Setup

```bash
# 1. Clone repository
git clone https://github.com/qiandali1999/vibex-proxy.git
cd vibex-proxy

# 2. Install dependencies
pip3 install fastapi uvicorn python-dotenv httpx

# 3. Configure environment
cp .env.example .env
# Edit .env with your RunningHub token

# 4. Start service
python3 vibex-openai-proxy-prod.py
```

### 📋 Get Authentication Info

1. Open VibeX: https://vibex.runninghub.cn
2. Press F12 to open Developer Tools
3. Send any message
4. Check Network tab for any request headers
5. Copy these to `.env`:
   - `rh-token`
   - `userid` (RH_USER_ID)
   - `username` (RH_USERNAME)
   - `x-tenant-id` (RH_TENANT_ID)

### 📡 API Endpoints

Available after deployment:

```
POST   /v1/chat/completions      # OpenAI compatible chat completion
GET    /v1/models               # List available models
GET    /health                  # Health check
GET    /stats                   # Server stats
GET    /docs                    # API documentation (Swagger)
```

### 💻 Usage Examples

#### curl

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Free-DSV4.1 Flash",
    "messages": [
      {"role": "user", "content": "Hello"}
    ]
  }'
```

#### Python

```python
from openai import OpenAI

client = OpenAI(
    api_key="fake-key",
    base_url="http://localhost:8000/v1/"
)

response = client.chat.completions.create(
    model="Free-DSV4.1 Flash",
    messages=[{"role": "user", "content": "Hello"}]
)

print(response.choices[0].message.content)
```

### ⚠️ Important Notes

1. **Keep browser open** - VibeX webpage must stay open for WebSocket connection
2. **Update token regularly** - Token expires (usually hours/days), refresh on 403 error
3. **Monitor logs** - Check `/var/log/vibex/vibex.log` regularly
4. **Production security** - Use Nginx reverse proxy + HTTPS in production

### 📚 Documentation

- [Full Deployment Guide](./LINUX-DEPLOYMENT.md)
- [Quick Deploy (10 mins)](./QUICK-DEPLOY.md)
- [Quick Start (5 mins)](./QUICKSTART.md)

### 📝 License

MIT License - See [LICENSE](./LICENSE)

### 🤝 Contribute

Issues and PRs welcome!

---

**Made with ❤️ for VibeX users**
