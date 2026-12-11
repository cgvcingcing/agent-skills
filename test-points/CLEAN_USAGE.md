# 清理脚本使用说明

如果仍在本包的本地 `workspace/` 下临时存放测试点产物，可使用 `clean.sh` 清理临时与输出文件（日常推荐直接在业务项目目录使用技能，无需把需求复制到此目录）。

```bash
./clean.sh
```

## 支持操作

1. 清理临时文件（`workspace/tmp/`、`tmp/`）
2. 清理测试点输出（`workspace/output/test-points/`）
3. 清理全部输出与临时文件
4. 清理输入文件（`workspace/input/requirements/`，需二次确认）
5. 完全重置 `workspace/`（需输入 `RESET` 确认）
6. 查看当前文件统计
