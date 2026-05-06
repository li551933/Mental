# Mental OS

Mental OS 是一个 Python 3.9 驱动的 AI 心理操作系统，用于帮助用户把真实困扰拆解成情绪、认知、需求、模式和 24 小时内可执行行动。

默认模式会接入真实模型，并通过 Safety、Emotion、Cognitive、Pattern、Action 多智能体顺序编排输出结构化 JSON。产品边界是心理自我觉察与成长支持，不做医学诊断，不替代心理咨询师。

## 模型配置

模型配置写在项目文件：

```text
config/model.json
```

真实 token 不建议写进默认配置。请复制本地覆盖文件：

```powershell
Copy-Item config\model.local.example.json config\model.local.json
```

然后编辑：

```text
config/model.local.json
```

把里面的 `ANTHROPIC_AUTH_TOKEN` 换成真实 token。`config/model.local.json` 已经写入 `.gitignore`，不会被提交。

### 当前默认模型配置

你给的服务地址是：

```text
https://modelservice.jdcloud.com/coding/anthropic
```

默认配置已经写在 `config/model.json`：

```json
{
  "env": {
    "MENTAL_OS_AI_MODE": "live",
    "MENTAL_OS_MODEL_PROVIDER": "anthropic",
    "ANTHROPIC_AUTH_TOKEN": "",
    "ANTHROPIC_BASE_URL": "https://modelservice.jdcloud.com/coding/anthropic",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "MiniMax-M2.5",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "GLM-5",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "Kimi-K2.5",
    "ANTHROPIC_MODEL": "GLM-5",
    "ANTHROPIC_REASONING_MODEL": "GLM-5"
  },
  "model": "haiku",
  "permissions": {
    "defaultMode": "acceptEdits"
  }
}
```

启动服务：

```powershell
python -m mental_os.server
```

当前 `config/model.json` 顶层写的是：

```json
{
  "model": "haiku"
}
```

所以实际会选择 `ANTHROPIC_DEFAULT_HAIKU_MODEL`，也就是 `MiniMax-M2.5`。

如果你想改用 `GLM-5`，把 `config/model.local.json` 写成：

```json
{
  "env": {
    "ANTHROPIC_AUTH_TOKEN": "你的真实 token"
  },
  "model": "opus"
}
```

`opus` 会映射到 `ANTHROPIC_DEFAULT_OPUS_MODEL=GLM-5`。

### 使用智谱 BigModel 直连

也可以在 `config/model.local.json` 里覆盖为智谱：

```json
{
  "env": {
    "MENTAL_OS_MODEL_PROVIDER": "zhipu",
    "ZAI_API_KEY": "你的智谱 API Key",
    "ZHIPU_MODEL": "glm-5.1"
  }
}
```

智谱直连会使用 `response_format: {"type": "json_object"}` 约束 JSON 输出，并关闭思考输出，避免推理文本污染接口响应。Anthropic-compatible 服务会通过 prompt 和运行时 JSON 校验保证结构稳定。

### 通用环境变量
项目配置文件和环境变量都支持。优先级是：

```text
系统环境变量 > config/model.local.json > config/model.json
```

```text
MENTAL_OS_AI_MODE=live|mock
MENTAL_OS_MODEL_PROVIDER=anthropic|zhipu
MENTAL_OS_MODEL_TIER=haiku|sonnet|opus
MENTAL_OS_TIMEOUT_SECONDS=45
MENTAL_OS_MAX_RETRIES=2
MENTAL_OS_TEMPERATURE=0.2
MENTAL_OS_MAX_TOKENS=1800
MENTAL_OS_DEBUG_MODEL_OUTPUT=true|false
MENTAL_OS_MODEL_LOG_PATH=logs/model-debug.log
```

## 模型返回调试

当前为了排查模型没有稳定返回 JSON 的问题，`config/model.json` 已打开：

```json
{
  "env": {
    "MENTAL_OS_DEBUG_MODEL_OUTPUT": "true",
    "MENTAL_OS_MODEL_LOG_PATH": "logs/model-debug.log"
  }
}
```

模型服务的原始返回会写到：

```text
logs/model-debug.log
```

后台服务也会尝试 `print` 同样内容。这个日志可能包含用户输入和模型分析结果，只适合本地调试；真实上线前必须关闭：

```json
{
  "env": {
    "MENTAL_OS_DEBUG_MODEL_OUTPUT": "false"
  }
}
```

开发或测试时可显式使用本地 mock：

```powershell
$env:MENTAL_OS_AI_MODE="mock"
python -m mental_os.server
```

## 运行

```bash
python -m mental_os.server
```

打开：

```text
http://127.0.0.1:8765
```

## 测试

```bash
python -m unittest discover -s tests
```

## 多智能体流程

1. 本地 Safety 规则先拦截明显高风险输入。
2. Safety Agent 调用模型做二次分诊。
3. 命中 high/crisis 时直接返回 safety JSON，不继续深度分析。
4. Emotion、Cognitive、Pattern、Action Agents 分别调用模型输出各自结构化 JSON。
5. 所有智能体输出都会做运行时校验，再合成为 `/api/analyze` 的稳定响应。
