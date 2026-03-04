"""
Teaching Agent — gRPC 服务启动入口
运行方式: uv run python -m main
"""
import asyncio
from grpc_server import serve

if __name__ == "__main__":
    asyncio.run(serve())
