# 服务端镜像。部署说明：docs/05-小程序版开发指南.md §5
FROM python:3.12-slim

# 思源黑体（OFL）：Linux 下 reportlab 渲染中文水印用，构建时放入 server/fonts/
COPY fonts/ /app/fonts/

WORKDIR /app
COPY server/requirements.txt .
# 核心引擎随镜像打入（CI 里从仓库根拷贝 watermark_studio/）
COPY watermark_studio/ /app/watermark_studio/
COPY server/app/ /app/app/
RUN pip install --no-cache-dir -r requirements.txt

ENV WM_JOBS_DIR=/data/wm-jobs
VOLUME ["/data/wm-jobs"]
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
