#!/bin/bash
# VibeX OpenAI Proxy - 一键部署脚本 (Linux)
# 支持: Ubuntu, Debian, CentOS
#
# 使用方法:
#   curl -fsSL https://raw.githubusercontent.com/qiandali1999/vibex-proxy/main/install.sh | bash
#
# 或本地运行:
#   chmod +x install.sh && ./install.sh

set -e

# ============= 颜色定义 =============
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============= 函数 =============

print_banner() {
    echo -e "${BLUE}"
    echo "======================================"
    echo "🚀 VibeX OpenAI 代理 - 一键部署"
    echo "======================================"
    echo -e "${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️ $1${NC}"
}

check_os() {
    if [[ "$OSTYPE" != "linux-gnu"* ]]; then
        print_error "此脚本仅支持 Linux"
        exit 1
    fi
    print_success "系统检查通过"
}

install_dependencies() {
    print_info "安装依赖..."

    if command -v apt &> /dev/null; then
        sudo apt update
        sudo apt install -y python3 python3-pip git curl
    elif command -v yum &> /dev/null; then
        sudo yum install -y python3 python3-pip git curl
    else
        print_error "不支持的包管理器"
        exit 1
    fi

    pip3 install --upgrade pip 2>/dev/null || pip install --upgrade pip 2>/dev/null
    pip3 install fastapi uvicorn python-dotenv httpx || pip install fastapi uvicorn python-dotenv httpx

    print_success "依赖安装完成"
}

setup_directories() {
    print_info "创建目录..."

    sudo mkdir -p /opt/vibex-proxy 2>/dev/null || mkdir -p /opt/vibex-proxy
    sudo mkdir -p /var/log/vibex 2>/dev/null || mkdir -p /var/log/vibex

    sudo chown -R $USER:$USER /opt/vibex-proxy 2>/dev/null || true
    sudo chown -R $USER:$USER /var/log/vibex 2>/dev/null || true

    print_success "目录创建完成"
}

clone_or_download() {
    print_info "下载代码..."

    if [ -d /opt/vibex-proxy/.git ]; then
        print_info "更新现有代码..."
        cd /opt/vibex-proxy
        git pull origin main
    else
        print_info "克隆仓库..."
        cd /opt/vibex-proxy
        git clone https://github.com/qiandali1999/vibex-proxy.git . 2>/dev/null || {
            # 如果 git clone 失败，尝试 wget/curl
            print_warning "Git 克隆失败，尝试 HTTP 下载..."
            curl -fsSL https://github.com/qiandali1999/vibex-proxy/archive/main.zip -o vibex-proxy.zip
            unzip -q vibex-proxy.zip
            mv vibex-proxy-main/* . 2>/dev/null || true
            rm -rf vibex-proxy.zip vibex-proxy-main
        }
    fi

    chmod +x /opt/vibex-proxy/vibex-openai-proxy-prod.py 2>/dev/null || true

    print_success "代码下载完成"
}

configure_env() {
    print_info "配置环境变量..."

    if [ -f /opt/vibex-proxy/.env.example ]; then
        cp /opt/vibex-proxy/.env.example /opt/vibex-proxy/.env.tmp
    fi

    echo ""
    echo "请输入 VibeX 认证信息 (从浏览器开发者工具获取):"
    echo ""

    read -p "RH_TOKEN: " RH_TOKEN
    read -p "RH_USER_ID: " RH_USER_ID
    read -p "RH_USERNAME: " RH_USERNAME
    read -p "RH_TENANT_ID: " RH_TENANT_ID

    if [ -z "$RH_TOKEN" ] || [ -z "$RH_USER_ID" ] || [ -z "$RH_USERNAME" ] || [ -z "$RH_TENANT_ID" ]; then
        print_error "配置信息不完整"
        exit 1
    fi

    echo ""
    echo "🔧 其他配置 (可选，按 Enter 使用默认值):"

    read -p "监听地址 [0.0.0.0]: " LISTEN_HOST
    LISTEN_HOST=${LISTEN_HOST:-0.0.0.0}

    read -p "监听端口 [8000]: " LISTEN_PORT
    LISTEN_PORT=${LISTEN_PORT:-8000}

    read -p "工作进程数 [4]: " WORKERS
    WORKERS=${WORKERS:-4}

    # 创建 .env 文件
    cat > /opt/vibex-proxy/.env << EOF
RH_TOKEN=$RH_TOKEN
RH_USER_ID=$RH_USER_ID
RH_USERNAME=$RH_USERNAME
RH_TENANT_ID=$RH_TENANT_ID

LISTEN_HOST=$LISTEN_HOST
LISTEN_PORT=$LISTEN_PORT
WORKERS=$WORKERS
EOF

    chmod 600 /opt/vibex-proxy/.env

    print_success "环境配置完成"
}

test_server() {
    print_info "测试服务器..."

    cd /opt/vibex-proxy

    # 后台运行测试
    timeout 5 python3 vibex-openai-proxy-prod.py &
    TEST_PID=$!
    sleep 2

    if kill -0 $TEST_PID 2>/dev/null; then
        print_success "服务器测试通过"
        kill $TEST_PID 2>/dev/null || true
        wait $TEST_PID 2>/dev/null || true
    else
        print_error "服务器启动失败"
        exit 1
    fi
}

setup_service() {
    print_info "设置服务..."

    echo ""
    echo "选择启动方式:"
    echo "1) systemd (推荐，原生 Linux 服务)"
    echo "2) supervisor (需要安装)"
    echo "3) nohup (简单，适合快速测试)"
    echo ""

    read -p "请选择 [1-3] (默认 1): " LAUNCH_METHOD
    LAUNCH_METHOD=${LAUNCH_METHOD:-1}

    case $LAUNCH_METHOD in
        1)
            setup_systemd
            ;;
        2)
            setup_supervisor
            ;;
        3)
            setup_nohup
            ;;
        *)
            print_error "无效选择"
            exit 1
            ;;
    esac
}

setup_systemd() {
    print_info "配置 systemd 服务..."

    sudo tee /etc/systemd/system/vibex-proxy.service > /dev/null << 'SYSTEMD_CONF'
[Unit]
Description=VibeX OpenAI Proxy
After=network.target

[Service]
Type=simple
User=USER_PLACEHOLDER
WorkingDirectory=/opt/vibex-proxy
EnvironmentFile=/opt/vibex-proxy/.env
ExecStart=/usr/bin/python3 /opt/vibex-proxy/vibex-openai-proxy-prod.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SYSTEMD_CONF

    # 替换用户名
    sudo sed -i "s/USER_PLACEHOLDER/$USER/g" /etc/systemd/system/vibex-proxy.service

    sudo systemctl daemon-reload
    sudo systemctl start vibex-proxy
    sudo systemctl enable vibex-proxy

    print_success "systemd 服务已启动"
    print_info "查看状态: sudo systemctl status vibex-proxy"
}

setup_supervisor() {
    print_info "安装并配置 supervisor..."

    if ! command -v supervisord &> /dev/null; then
        sudo apt install -y supervisor 2>/dev/null || sudo yum install -y supervisor
    fi

    sudo tee /etc/supervisor/conf.d/vibex-proxy.conf > /dev/null << 'SUPERVISOR_CONF'
[program:vibex-proxy]
directory=/opt/vibex-proxy
command=/usr/bin/python3 /opt/vibex-proxy/vibex-openai-proxy-prod.py
autostart=true
autorestart=true
startsecs=10
stopwaitsecs=10
redirect_stderr=true
stdout_logfile=/var/log/vibex/vibex.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=10
SUPERVISOR_CONF

    sudo supervisorctl reread
    sudo supervisorctl update
    sudo supervisorctl start vibex-proxy

    print_success "supervisor 服务已启动"
    print_info "查看状态: sudo supervisorctl status vibex-proxy"
}

setup_nohup() {
    print_info "使用 nohup 启动..."

    cd /opt/vibex-proxy
    source .env
    nohup python3 vibex-openai-proxy-prod.py > /var/log/vibex/vibex.log 2>&1 &

    print_success "服务已在后台启动"
    print_info "查看日志: tail -f /var/log/vibex/vibex.log"
}

print_completion() {
    echo ""
    echo -e "${GREEN}======================================"
    echo "✅ 部署完成！"
    echo "======================================${NC}"
    echo ""
    echo "🌐 服务信息:"
    echo "   地址: http://your-server-ip:8000"
    echo "   API: http://your-server-ip:8000/v1/chat/completions"
    echo "   健康检查: http://your-server-ip:8000/health"
    echo "   文档: http://your-server-ip:8000/docs"
    echo ""
    echo "📊 查看日志:"
    echo "   tail -f /var/log/vibex/vibex.log"
    echo ""
    echo "🔧 管理命令:"
    echo "   # systemd:"
    echo "   sudo systemctl status vibex-proxy"
    echo "   sudo systemctl restart vibex-proxy"
    echo "   sudo systemctl stop vibex-proxy"
    echo ""
    echo "📝 配置文件:"
    echo "   /opt/vibex-proxy/.env"
    echo "   /opt/vibex-proxy/vibex-openai-proxy-prod.py"
    echo ""
    echo "⚠️ 重要提示:"
    echo "   1. 确保浏览器中 VibeX 网页保持打开"
    echo "   2. 在 VibeX 中运行 WebSocket 拦截器"
    echo "   3. Token 有有效期，定期更新"
    echo ""
    echo "🧪 测试 API:"
    echo "   curl http://localhost:8000/health"
    echo ""
}

# ============= 主函数 =============

main() {
    print_banner
    check_os
    install_dependencies
    setup_directories
    clone_or_download
    configure_env
    test_server
    setup_service
    print_completion
}

main "$@"
