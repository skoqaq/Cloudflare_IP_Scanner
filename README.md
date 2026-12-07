# Cloudflare IP Scanner

一个扫描 Cloudflare Anycast IP 并获取其 `CF-RAY` 节点标识的轻量多线程工具。

## 环境要求

- Python 3.10+
- 安装依赖：

```bash
pip install -r requirements.txt
```

## 使用方法

```bash
# 默认读取 colo-data.txt，10 线程，超时 2.0s
python colo.py

# 自定义输入文件、输出文件、线程数与超时时间
python colo.py --input colo-data.txt --output output.txt --workers 20 --timeout 1.5
```

### 参数说明

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `-i`, `--input` | `colo-data.txt` | 输入 IP 列表文件（每行一个 IP，支持 `#` 注释） |
| `-o`, `--output` | 无 | 可选输出文件路径，用于保存检测结果 |
| `-w`, `--workers` | `10` | 并发线程数 |
| `-t`, `--timeout` | `2.0` | 单次 HTTP HEAD 请求超时时间（秒） |

## 注意事项

- 仅供网络测试与学习研究使用。
