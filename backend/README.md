# 后端启动说明

本目录使用 `uv` 管理 Python、依赖和运行环境。

## 安装依赖

```powershell
uv sync
```

## 启动 FastAPI

```powershell
uv run main.py
```

启动成功后：

- API 根地址：`http://127.0.0.1:8000`
- 健康检查：`http://127.0.0.1:8000/api/health`
- Swagger 文档：`http://127.0.0.1:8000/docs`

停止服务时在当前终端按 `Ctrl+C`。

## 测试

```powershell
uv run pytest -q
```
