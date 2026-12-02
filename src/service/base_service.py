"""应用入口已拆分到 src/main.py、src/router/、src/service/chat_service.py。

此文件仅保留旧启动命令的兼容：
    python -m src.service.base_service
新代码请使用：
    python -m src.main
"""

from src.main import app, run

if __name__ == '__main__':
    run()
