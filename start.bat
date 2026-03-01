@echo off
echo ================================
echo DataAgent 智能数据交互系统
echo ================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

:: 检查 Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Node.js，请先安装 Node.js 18+
    pause
    exit /b 1
)

echo [1/4] 安装后端依赖...
cd backend
pip install -r requirements.txt -q

echo [2/4] 安装前端依赖...
cd ..\frontend
call npm install

echo [3/4] 配置环境变量...
cd ..\backend
if not exist .env (
    copy .env.example .env >nul
    echo 请编辑 backend\.env 文件，设置 DEEPSEEK_API_KEY
    echo.
    notepad .env
)

echo [4/4] 启动服务...
echo.
echo 后端服务: http://127.0.0.1:8000
echo 前端服务: http://localhost:5173
echo.
echo 正在启动后端服务...
start "DataAgent Backend" cmd /c "python main.py"

timeout /t 3 >nul

echo 正在启动前端服务...
cd ..\frontend
start "DataAgent Frontend" cmd /c "npm run dev"

echo.
echo 服务已启动！
echo 按任意键打开浏览器...
pause >nul
start http://localhost:5173
