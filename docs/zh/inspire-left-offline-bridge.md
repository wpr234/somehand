# INSPIRE 左手机械手离线桥接

该桥接层用于对 somehand 归一化左手目标做无传输的离线验证，并刻意与 CLI、runtime session 和 controller backend 隔离。

```text
somehand q6
  -> finite validation
  -> clamp [0,1]
  -> INSPIRE left indices 6..11
  -> Fake sink
```

q6 顺序固定如下：

| q6 索引 | 关节 |
| ---: | --- |
| 0 | `pinky` |
| 1 | `ring` |
| 2 | `middle` |
| 3 | `index` |
| 4 | `thumb_bend` |
| 5 | `thumb_rotation` |

`LeftHandTarget` 只接受恰好六个有限数值，否则拒绝整条输入。有效值会转换到浮点域并裁剪到 `[0, 1]`。

`build_inspire_left_only_command` 要求显式设置 `left_only_enabled=True` 防护。它构造一个 12 维离线容器，并把 q6 写入索引 6～11。索引 0～5 只是用于离线形状验证的无效占位，不得解释为另一只手的命令，此接口也不得用于双手控制。

`InspireLeftOfflineBridge.check_timeout` 绝不会构造兜底姿态。超时只返回 `BridgeStatus.NO_NEW_COMMAND`，不发送全零、全一、张开、闭合或归零命令。之后到达的新有效输入仍会正常输出。

`InspireCommandSink` 是抽象输出边界。目前唯一实现是 `FakeInspireCommandSink`，仅在内存中保存已接收命令数、最后一条命令及其时间戳，以及最后一次拒绝的原因和时间戳。

真实 DDS 发布、`rt/inspire/cmd`、串口输出、ROS 2 节点以及真实机械手或机器人输出均未实现。该离线模块未接入任何 CLI 命令或 real backend。

