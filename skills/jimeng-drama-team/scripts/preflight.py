"""试跑当前任务使用的工具。分镜前，复核 Codex 根据剧本列出并逐张看过的参考图。"""
import argparse
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def run(script, *args):
    if not (HERE / script).is_file():
        raise RuntimeError(f"团队版缺少 {script}，请先从团队仓库补齐。")
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(HERE / script), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
    )
    if result.returncode:
        raise RuntimeError(f"{script} 无法运行。{result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def tools(ecommerce, breakdown):
    counter = "ecommerce/count_chars.py" if ecommerce else "count_chars.py"
    report = json.loads(run(counter, "--duration", "10", "甲：请坐。", "乙：谢谢。", "--json"))
    if not isinstance(report, dict) or report.get("lineCount") != 2 or report.get("turns") != 1:
        raise RuntimeError(f"{counter} 没有正确读出试用对白。")
    if breakdown:
        for script in ("breakdown/validate.py", "breakdown/project.py"):
            run(script, "--help")
    print(f"已试跑 Python {sys.version.split()[0]} 和{'电商' if ecommerce else '普通短剧'}计时工具" +
          ("、剧本拆解工具。" if breakdown else "。"))


def value(item, name):
    field = item.get(name)
    return field.strip() if isinstance(field, str) else ""


def check_images(source):
    # 由 Codex 先按剧本列齐，再看图填写。这里不猜文件内容或替代看图。
    raw = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8-sig")
    try:
        items = json.loads(raw.lstrip("\ufeff"))
    except json.JSONDecodeError as exc:
        raise ValueError("参考图记录无法读取，请先检查记录内容。") from exc
    if not isinstance(items, list) or not items:
        raise ValueError("没有本次需要的参考图记录。")
    issues = []
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            issues.append(f"第 {i} 项缺少参考图记录。")
            continue
        name = value(item, "用途") or f"第 {i} 项"
        problem = value(item, "问题")
        path = value(item, "文件")
        if problem:
            issues.append(f"{name}，{problem}")
            continue
        if path:
            try:
                with Path(path).open("rb") as handle:
                    if not handle.read(1):
                        issues.append(f"{name}，文件是空的。")
                        continue
            except (OSError, ValueError) as exc:
                issues.append(f"{name}，打不开文件 {path}。{exc}")
                continue
        elif not value(item, "附件"):
            issues.append(f"{name}，还缺对应的图片。")
            continue
        if not value(item, "看见"):
            issues.append(f"{name}，还没有看清并核对图中细节。")
    if issues:
        raise ValueError("\n".join(issues))
    print(f"已核对 {len(items)} 项参考记录。图片内容仍须由 Codex 逐张查看并确认。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ecommerce", action="store_true", help="试跑电商计时工具")
    parser.add_argument("--breakdown", action="store_true", help="同时试跑剧本拆解工具")
    parser.add_argument("--images", metavar="记录文件", help="检查本次参考图记录，- 表示从标准输入读取")
    args = parser.parse_args()
    try:
        tools(args.ecommerce, args.breakdown)
        if args.images is not None:
            check_images(args.images)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"请先解决以下问题再继续。\n{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
