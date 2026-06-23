# 环境安装说明

## 原因说明

若使用 **Python 3.13**（当前系统默认 `python3`）安装原版 `requirements.txt`，会在 **Pillow 8.4.0** 处失败。  
此外 **Django 2.2** 不支持 3.12+，即使 Pillow 装上了，Django 也无法正常运行。

README 推荐 **Python 3.9.x**（或 3.10）。

## 推荐：Conda 创建 Python 3.9 环境

你本机已有 Miniforge/Conda，请**不要**继续用 `python3 -m venv .venv`（会绑定到 3.13）。

```bash
cd /Users/avalon/Agents_Town_DeepSeek

# 删除错误的 3.13 虚拟环境（可选）
rm -rf .venv

# 新建 3.9 环境
conda create -n agents_town python=3.9 -y
conda activate agents_town

# 安装 MVP 精简依赖（足够跑 reverie + Django）
pip install -r requirements-mvp.txt

# 若 MVP 已跑通，再装完整依赖（可选，用于论文复现/绘图）
# pip install -r requirements.txt
```

## 配置 API Key

```bash
export DEEPSEEK_API_KEY="你的密钥"
```

## 验证

```bash
python --version   # 应显示 3.9.x
cd reverie/backend_server
python test.py
```

## 启动小镇

终端 1：

```bash
conda activate agents_town
cd environment/frontend_server
python manage.py runserver
```

终端 2：

```bash
conda activate agents_town
export DEEPSEEK_API_KEY="你的密钥"
cd reverie/backend_server
python reverie.py
```

Fork：`base_the_ville_isabella_maria_klaus_zh`，浏览器打开 http://localhost:8000/simulator_home ，输入 `run 10`。
