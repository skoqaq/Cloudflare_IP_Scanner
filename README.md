# Cloudflare IP Scanner

一个扫描 Cloudflare IP 地址及其地理位置的工具。

## 要求

- Python 3.7 或更高版本
- `nohup` 命令（Linux/macOS）

## 使用方法

### 基础运行
```bash
python colo.py > output.txt
```

### 后台运行（推荐）
```bash
nohup python colo.py > output.txt 2>&1 &
```

### 查看进度
```bash
tail -f output.txt
```

## 注意事项

- 扫描可能耗时较长，建议使用 `nohup` 后台运行
- 仅供学习和研究使用
- 该项目已停止维护

## 输出

结果保存在 `output.txt` 中，包含 IP 地址、地理位置等信息。