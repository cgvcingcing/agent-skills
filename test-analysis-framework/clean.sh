#!/bin/bash
# 测试点分析本地工作区清理脚本（可选）

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$SCRIPT_DIR}"

WORKSPACE_DIR="$PROJECT_ROOT/workspace"
TMP_DIR="$WORKSPACE_DIR/tmp"
ROOT_TMP_DIR="$PROJECT_ROOT/tmp"
INPUT_DIR="$WORKSPACE_DIR/input/requirements"
TEST_POINTS_DIR="$WORKSPACE_DIR/output/test-points"

ensure_directories() {
    mkdir -p "$TMP_DIR" "$ROOT_TMP_DIR" "$INPUT_DIR" "$TEST_POINTS_DIR"
}

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

show_menu() {
    echo ""
    echo "=================================="
    echo "  提炼测试点工作区清理脚本"
    echo "=================================="
    echo ""
    echo "  1. 清理临时文件 (workspace/tmp/)"
    echo "  2. 清理测试点输出 (workspace/output/test-points/)"
    echo "  3. 清理全部输出与临时文件"
    echo "  4. 清理输入文件 (workspace/input/requirements/)"
    echo "  5. 完全重置工作区"
    echo "  6. 查看当前文件统计"
    echo "  0. 退出"
    echo ""
}

count_files() {
    echo -e "${GREEN}当前文件统计：${NC}"
    for label_dir in "临时文件:$TMP_DIR" "测试点输出:$TEST_POINTS_DIR" "需求输入:$INPUT_DIR"; do
        label="${label_dir%%:*}"
        dir="${label_dir#*:}"
        if [ -d "$dir" ]; then
            cnt=$(find "$dir" -type f 2>/dev/null | wc -l)
            echo "  $label ($dir): $cnt 个"
        fi
    done
}

clean_tmp() {
    ensure_directories
    rm -rf "$TMP_DIR"/* "$ROOT_TMP_DIR"/*
    echo -e "${GREEN}临时文件清理完成${NC}"
}

clean_test_points() {
    ensure_directories
    rm -rf "$TEST_POINTS_DIR"/*
    echo -e "${GREEN}测试点输出清理完成${NC}"
}

clean_input() {
    echo -e "${RED}警告：此操作将删除 $INPUT_DIR 下的全部文件！${NC}"
    read -p "确定要继续吗？(yes/no): " confirm
    if [ "$(echo "$confirm" | tr '[:upper:]' '[:lower:]')" = "yes" ]; then
        ensure_directories
        rm -rf "$INPUT_DIR"/*
        echo -e "${GREEN}输入文件清理完成${NC}"
    else
        echo -e "${YELLOW}已取消${NC}"
    fi
}

reset_workspace() {
    echo -e "${RED}警告：此操作将清空工作区的所有输入、输出与临时文件！${NC}"
    read -p "确定要继续吗？输入 'RESET' 确认: " confirm
    if [ "$(echo "$confirm" | tr '[:lower:]' '[:upper:]')" = "RESET" ]; then
        ensure_directories
        rm -rf "$TMP_DIR"/* "$TEST_POINTS_DIR"/* "$INPUT_DIR"/* "$ROOT_TMP_DIR"/*
        echo -e "${GREEN}工作区重置完成${NC}"
    else
        echo -e "${YELLOW}已取消${NC}"
    fi
}

main() {
    while true; do
        show_menu
        read -p "请输入选项 (0-6): " choice
        case $choice in
            1) clean_tmp ;;
            2) clean_test_points ;;
            3) clean_test_points; clean_tmp ;;
            4) clean_input ;;
            5) reset_workspace ;;
            6) count_files ;;
            0) exit 0 ;;
            *) echo -e "${RED}无效选项${NC}" ;;
        esac
    done
}

main
