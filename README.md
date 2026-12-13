# Cloudflare IP Scanner

一个扫描 Cloudflare Anycast IP、测量 HTTP HEAD 延迟并按 `CF-RAY` 节点代码筛选的轻量多线程工具。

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

# 仅保留 HKG/NRT/SIN 节点，按延迟升序排列并输出 JSON
python colo.py --colo HKG,NRT,SIN --sort --json --output result.json
```

### 参数说明

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `-i`, `--input` | `colo-data.txt` | 输入 IP 列表文件（每行一个 IPv4/IPv6，支持 `#` 注释） |
| `-o`, `--output` | 无 | 可选输出文件路径，用于保存检测结果 |
| `-w`, `--workers` | `10` | 并发线程数 |
| `-t`, `--timeout` | `2.0` | 单次 HTTP HEAD 请求超时时间（秒） |
| `-c`, `--colo` | 无 | 逗号分隔的 Cloudflare 节点代码过滤（如 `HKG,NRT`） |
| `--sort` | 关闭 | 按延迟（ms）从低到高排序输出 |
| `--json` | 关闭 | 以 JSON 格式输出结构化结果 |

## 预编译版本（Windows）

不想配 Python 环境的话，可以直接从 [Releases](https://github.com/skoqaq/Cloudflare_IP_Scanner/releases) 下载已做 Authenticode 代码签名的单文件版本 `cf-ip-scanner.exe` 与配套的 `colo-data.txt`：

```powershell
# 核对文件哈希与 GPG 分离签名（可选）
Get-FileHash .\cf-ip-scanner.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
gpg --verify .\SHA256SUMS.txt.asc .\SHA256SUMS.txt

# 验证可执行文件数字签名
Get-AuthenticodeSignature .\cf-ip-scanner.exe
```

## 注意事项

- 仅供网络测试与学习研究使用。
