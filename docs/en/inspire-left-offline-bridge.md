# INSPIRE Left-Hand Offline Bridge

This bridge is a transport-free validation layer for normalized somehand left-hand targets. It is intentionally separate from the CLI, runtime sessions, and controller backends.

```text
somehand q6
  -> finite validation
  -> clamp [0,1]
  -> INSPIRE left indices 6..11
  -> Fake sink
```

The q6 order is fixed:

| q6 index | Joint |
| ---: | --- |
| 0 | `pinky` |
| 1 | `ring` |
| 2 | `middle` |
| 3 | `index` |
| 4 | `thumb_bend` |
| 5 | `thumb_rotation` |

`LeftHandTarget` rejects the entire input unless it contains exactly six finite numeric values. Valid values are converted to floating point and clamped to `[0, 1]`.

`build_inspire_left_only_command` requires the explicit `left_only_enabled=True` guard. It creates a 12-value offline container and places q6 at indices 6 through 11. Indices 0 through 5 are inert placeholders for offline shape validation only. They must not be interpreted as a second-hand command, and this interface must not be used for bi-hand control.

`InspireLeftOfflineBridge.check_timeout` never creates a fallback pose. On timeout it returns `BridgeStatus.NO_NEW_COMMAND`; it does not emit all-zero, all-one, open, closed, or homing commands. A later valid input is delivered normally.

`InspireCommandSink` is the output boundary. The only implementation is `FakeInspireCommandSink`, which stores the accepted-command count, last command and timestamp, plus the last rejection reason and timestamp in memory.

Real DDS publishing, `rt/inspire/cmd`, serial output, ROS 2 nodes, and real hand or robot output are not implemented. The offline module is not connected to any CLI command or real backend.

