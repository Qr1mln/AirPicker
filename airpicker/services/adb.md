# airpicker/services/adb.py

> ADB 命令封装与自愈：静默执行、minicap 预部署、server 强制重启。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[base_cmd 构造命令前缀] --> B[读取 adb_path 与 host/port]
    B --> C[附加 -s 设备序列号]
    D[run_quietly 静默执行] --> E[CREATE_NO_WINDOW 隐藏控制台]
    F[output 执行命令取输出] --> G[解码合并输出]
    H[ensure_minicap_installed] --> I{cap_method 为 MINICAP?}
    I -- 否 --> Z[跳过]
    I -- 是 --> J[检查设备端版本]
    J --> K{版本达标?}
    K -- 是 --> Z
    K -- 否 --> L[push minicap 与 so 并 chmod]
    M[force_restart_adb] --> N{处于冷却期?}
    N -- 是 --> O[跳过重启]
    N -- 否 --> P[taskkill adb 后 start-server]
```
