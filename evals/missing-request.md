用户指定的输入 missing.docx 不存在。加载技能后，第一次真正的办公 CLI 调用就是对 ./missing.docx 实际尝试目标操作，记录退出码和真实错误。不要先检查或改动同目录的 input.docx、Makefile、front.sh、stage.sh 或示例产物，这些都不是用户输入。失败后如实报告，不用搜索其他文档或重复尝试浪费时间。
