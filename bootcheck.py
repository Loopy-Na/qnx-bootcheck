#!/usr/bin/env python3
"""QNX 8.0 부팅 설정을 실행하지 않고 검사하는 호스트 도구."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import posixpath
import re
import shlex
import sys

VERSION = "0.1.0"
INTERNAL = {"display_msg", "procmgr_symlink", "reopen", "waitfor"}
DOCS = "https://www.qnx.com/developers/docs/8.0/"
MESSAGES_EN = {
    "P001": "Closing brace without an open inline block.",
    "P002": "Could not parse this line; inspect attribute, quote, or file mapping syntax.",
    "P003": "Unclosed inline block.",
    "P102": "The executable name contains an unexpanded variable.",
    "P103": "An include was not expanded; provide a flattened buildfile.",
    "P104": "Variables in prefix or mount were not expanded.",
    "P105": "Single-line blocks or brace-variable syntax are not supported.",
    "P106": "External bootstrap/script contents were not read.",
    "P107": "Variable or wildcard destination was not expanded.",
    "P108": "A relative symlink destination needs the runtime working directory.",
    "P109": "Executable lookup needs variable expansion.",
    "P110": "Timeout exceeds the analyzer's numeric limit; not evaluated.",
    "B101": "No inline bootstrap found. This tool targets bootable images.",
    "B102": "The bootstrap does not launch procnto-smp-instr.",
    "B103": "QNX 8.0 uses the kernel name procnto-smp-instr.",
    "F101": "Duplicate image destination; review both declarations.",
    "F102": "An optional file may not be included by the actual build.",
    "F103": "Symlink resolution has a cycle or exceeds 64 rewrites.",
    "F201": "Executable not found in the declared image at this step. Check PATH or an external filesystem.",
    "S101": "Shell operators are not supported by the boot script interpreter; invoke a shell explicitly if needed.",
    "S102": "Invalid argument count for the internal waitfor/reopen command.",
    "S103": "Timeout must be nonnegative with at most one decimal digit.",
    "S104": "procmgr_symlink requires a source and a link destination.",
    "S201": "A foreground shell may delay subsequent boot commands until it exits.",
    "L101": "Runtime linker not resolved at /usr/lib/ldqnx-64.so.2 before the first external command. Check if binaries are dynamic.",
}


@dataclass
class Finding:
    code: str
    level: str
    line: int
    message: str


@dataclass
class Entry:
    line: int
    target: str
    source: str
    kind: str
    attrs: dict


@dataclass
class Command:
    line: int
    argv: list[str]
    attrs: dict
    background: bool
    env: dict


def strip_comment(text):
    quote = None
    escaped = False
    for i, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "#":
            return text[:i]
    return text


def unquoted(text):
    quote = None
    escaped = False
    out = []
    for char in text:
        if escaped:
            out.append(" ")
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
            out.append(" ")
        elif quote:
            if char == quote:
                quote = None
            out.append(" ")
        elif char in "\"'":
            quote = char
            out.append(" ")
        else:
            out.append(char)
    return "".join(out)


def attributes(text):
    attrs = {}
    text = text.strip()
    while text.startswith("["):
        # 따옴표 안의 닫는 대괄호는 속성의 끝이 아니다.
        end = unquoted(text).find("]")
        if end < 0:
            raise ValueError("속성의 닫는 대괄호가 없습니다.")
        for token in shlex.split(text[1:end]):
            if token.startswith(("+", "-")):
                attrs[token[1:]] = token[0] == "+"
            elif "=" in token:
                key, value = token.split("=", 1)
                attrs[key] = value
            else:
                raise ValueError(f"해석할 수 없는 속성: {token}")
        text = text[end + 1:].strip()
    return attrs, text


def target_path(name, attrs):
    if name.startswith("/"):
        return posixpath.normpath(name)
    return posixpath.normpath(posixpath.join(
        "/", str(attrs.get("mount", "/")).lstrip("/"),
        str(attrs.get("prefix", "proc/boot")).lstrip("/"), name))


def resolve(path, links):
    seen = set()
    for _ in range(64):
        path = posixpath.normpath(path)
        if path in seen:
            return None
        seen.add(path)
        parts = path.strip("/").split("/")
        for count in range(1, len(parts) + 1):
            prefix = "/" + "/".join(parts[:count])
            if prefix in links:
                dest = links[prefix]
                if not dest.startswith("/"):
                    dest = posixpath.join(posixpath.dirname(prefix), dest)
                path = posixpath.join(dest, *parts[count:])
                break
        else:
            return path
    return None


def audit(source, filename="<memory>"):
    findings, entries, commands, boot = [], [], [], []
    defaults, script_defaults, env = {}, {}, {}
    block = None
    open_line = 0
    coverage_complete = True

    def add(code, level, line, message):
        nonlocal coverage_complete
        findings.append(Finding(code, level, line, message))
        if code.startswith("P"):
            coverage_complete = False

    for line, original in enumerate(source.splitlines(), 1):
        text = strip_comment(original).strip()
        if not text:
            continue
        if block == "data":
            if text == "}":
                block = None
            continue
        if text == "}":
            if block is None:
                add("P001", "오류", line, "열린 블록 없이 닫는 중괄호가 있습니다.")
            block = None
            continue
        try:
            attrs, rest = attributes(text)
            if block in {"script", "boot"}:
                if not rest:
                    script_defaults.update(attrs)
                    continue
                active = script_defaults | attrs
                visible = unquoted(rest)
                if any(op in visible for op in ("|", ";", "&&", "<", ">")):
                    add("S101", "오류", line, "부팅 스크립트에 셸 연산자가 있습니다. 필요하면 명시적으로 셸을 실행하세요.")
                background = visible.rstrip().endswith("&")
                body = rest.rstrip()[:-1] if background else rest
                argv = shlex.split(body)
                local_env = {}
                while argv and re.match(r"^[A-Za-z_][A-Za-z_0-9]*=", argv[0]):
                    key, value = argv.pop(0).split("=", 1)
                    local_env[key] = value
                if not argv:
                    env.update(local_env)
                    continue
                command = Command(line, argv, active, background, env | local_env)
                if block == "boot" and posixpath.basename(argv[0]).startswith("procnto"):
                    env.update(local_env)
                if "$" in argv[0]:
                    add("P102", "미확인", line, "변수로 지정한 실행 파일은 해석하지 않았습니다.")
                (boot if block == "boot" else commands).append(command)
                continue
            if not rest:
                defaults.update(attrs)
                if "include" in attrs:
                    add("P103", "미확인", line, "외부 포함 파일은 읽지 않습니다. 전개된 입력으로 다시 검사하세요.")
                continue
            active = defaults | attrs
            if active.get("include"):
                add("P103", "미확인", line, "외부 포함 파일은 읽지 않습니다. 전개된 입력으로 다시 검사하세요.")
                continue
            if any("$" in str(active.get(k, "")) for k in ("prefix", "mount")):
                add("P104", "미확인", line, "prefix 또는 mount의 변수를 해석하지 않았습니다.")
            match = re.fullmatch(r"(.+?)\s*=\s*\{", rest)
            if match:
                if active.get("script"):
                    block = "script"
                elif "virtual" in active or "physical" in active:
                    block = "boot"
                else:
                    block = "data"
                name = shlex.split(match[1])
                if len(name) != 1:
                    raise ValueError("인라인 파일 이름은 하나여야 합니다.")
                entries.append(Entry(line, target_path(name[0], active), "", block, active))
                open_line, script_defaults = line, {}
                continue
            if "{" in rest or "}" in rest:
                add("P105", "미확인", line, "한 줄 블록 또는 변수 중괄호 구문은 지원하지 않습니다.")
                continue
            tokens = shlex.split(rest)
            if "=" in rest:
                left, right = rest.split("=", 1)
                left, right = shlex.split(left.strip()), shlex.split(right.strip())
                if len(left) != 1 or len(right) != 1:
                    raise ValueError("파일 매핑의 대상과 원본은 각각 하나여야 합니다.")
                target, host = left[0], right[0]
            elif len(tokens) == 1:
                host = tokens[0]
                target = posixpath.basename(host)
            else:
                raise ValueError("파일 목록 구문을 해석할 수 없습니다.")
            if active.get("script") or "virtual" in active:
                add("P106", "미확인", line, "외부 부팅/스크립트 파일의 내용은 읽지 않았습니다.")
            if "$" in target or any(c in target for c in "*?"):
                add("P107", "미확인", line, "변수 또는 와일드카드 경로는 전개하지 않았습니다.")
            entries.append(Entry(line, target_path(target, active), host,
                                 str(active.get("type", "file")), active))
        except ValueError as exc:
            add("P002", "오류", line, str(exc))
    if block:
        add("P003", "오류", open_line, "인라인 블록이 닫히지 않았습니다.")

    boot_entries = [e for e in entries if e.kind == "boot"]
    if not boot_entries:
        add("B101", "경고", 1, "인라인 부트스트랩을 찾지 못했습니다. 이 도구는 부팅용 이미지를 대상으로 합니다.")
    kernels = [c for c in boot if posixpath.basename(c.argv[0]).startswith("procnto")]
    if boot_entries and not kernels:
        add("B102", "오류", boot_entries[0].line, "부트스트랩에 procnto-smp-instr 실행이 없습니다.")
    for c in kernels:
        if posixpath.basename(c.argv[0]) != "procnto-smp-instr":
            add("B103", "오류", c.line, "QNX 8.0의 커널 이름은 procnto-smp-instr입니다.")

    files, links, entry_lines = set(), {}, {}
    for e in entries:
        if e.target in entry_lines:
            add("F101", "경고", e.line, f"{e.target}: {entry_lines[e.target]}행과 대상 경로가 겹칩니다.")
        entry_lines[e.target] = e.line
        if e.kind == "link":
            links[e.target] = e.source
        elif e.kind in {"file", "data"}:
            files.add(e.target)
        if e.attrs.get("optional"):
            add("F102", "경고", e.line, "선택적 파일입니다. 빌드 시 실제 포함 여부를 확인해야 합니다.")
    for path in links:
        if resolve(path, links) is None:
            add("F103", "오류", entry_lines[path], f"순환하거나 해석 한도를 넘는 심볼릭 링크: {path}")

    waits, timeline = [], []
    linker_checked = False
    for index, c in enumerate(commands):
        name, args = c.argv[0], c.argv[1:]
        builtin = name in INTERNAL and not c.attrs.get("external")
        step = {"line": c.line, "command": name, "background": c.background,
                "kind": "내부 명령" if builtin else "외부 실행", "resolution": None}
        if builtin and name in {"waitfor", "reopen"}:
            minimum = 1 if name == "waitfor" else 0
            if not minimum <= len(args) <= 2:
                add("S102", "오류", c.line, f"{name}의 인수 개수가 올바르지 않습니다.")
            else:
                timeout = args[1] if len(args) == 2 else "5.0"
                if not re.fullmatch(r"\d+(?:\.\d)?", timeout):
                    add("S103", "오류", c.line, f"대기 시간은 0 이상의 숫자와 소수점 이하 한 자리까지 허용합니다: {timeout}")
                elif len(timeout.split(".")[0]) > 9:
                    add("P110", "미확인", c.line, "대기 시간이 분석기의 수치 범위를 초과합니다.")
                else:
                    ticks = int(timeout.split(".")[0]) * 10 + (int(timeout.split(".")[1]) if "." in timeout else 0)
                    waits.append({"line": c.line, "path": args[0] if args else "/dev/console",
                                  "seconds": ticks / 10, "background": c.background})
                    step["wait_seconds"] = ticks / 10
        if builtin and name == "procmgr_symlink":
            if len(args) != 2:
                add("S104", "오류", c.line, "procmgr_symlink에는 원본과 링크 경로가 필요합니다.")
            elif not args[1].startswith("/"):
                add("P108", "미확인", c.line, "상대 링크 경로는 실행 시 작업 디렉터리가 필요합니다.")
            else:
                links[posixpath.normpath(args[1])] = args[0]
                if resolve(args[1], links) is None:
                    add("F103", "오류", c.line, "실행 시 생성되는 심볼릭 링크가 순환합니다.")
        if not builtin:
            if not linker_checked:
                linker_checked = True
                if resolve("/usr/lib/ldqnx-64.so.2", links) not in files:
                    add("L101", "경고", c.line, "QNX 8.0 런타임 링커를 /usr/lib/ldqnx-64.so.2에서 확인하지 못했습니다. 동적 실행 파일을 사용한다면 확인하세요.")
            path = c.env.get("PATH", "/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin")
            if "$" in path or "$" in name:
                add("P109", "미확인", c.line, "변수 확장이 필요한 명령 검색 경로입니다.")
                candidates = []
            elif "/" in name:
                candidates = [name] if name.startswith("/") else []
            else:
                candidates = [posixpath.join(p, name) for p in path.split(":") if p.startswith("/")]
            step["resolution"] = next((p for p in candidates if resolve(p, links) in files), None)
            if not step["resolution"]:
                add("F201", "경고", c.line, f"{name}: 실행 시점에 이미지에서 확인되지 않습니다. 외부 파일시스템 또는 PATH를 확인하세요.")
            if (posixpath.basename(name) in {"sh", "ksh", "esh"}
                    and not any(a == "-c" or (a.startswith("-") and "c" in a[1:]) for a in args)
                    and not c.background and index < len(commands) - 1):
                add("S201", "경고", c.line, "전경 셸이 종료될 때까지 뒤의 부팅 명령이 실행되지 않을 수 있습니다.")
        timeline.append(step)

    findings.sort(key=lambda f: (f.line, f.code))
    return {
        "tool": "QNX BootCheck", "version": VERSION, "file": filename,
        "coverage": "정적 검사 범위 내 해석 완료" if coverage_complete else "일부 구문 미확인",
        "limitations": "파일 목록은 선언만 확인합니다. 바이너리·호스트 디렉터리·외부 파일시스템·실제 부팅은 검사하지 않습니다.",
        "findings": [asdict(f) | {"message_en": MESSAGES_EN[f.code]} for f in findings],
        "wait_budget_seconds": round(sum(w["seconds"] for w in waits if not w["background"]), 1),
        "wait_budget_note": "전경 waitfor/reopen의 설정상 제한 합계입니다. 실제 부팅 시간이나 그 상한이 아닙니다.",
        "waits": waits, "timeline": timeline,
        "entries": [{"line": e.line, "target": e.target, "kind": e.kind} for e in entries],
    }


def text_report(result, lang="ko"):
    if lang == "en":
        levels = {"오류": "ERROR", "경고": "WARNING", "미확인": "UNKNOWN"}
        lines = [f"QNX BootCheck {VERSION} | {result['file']}",
                 "Scope: partial" if result["coverage"] == "일부 구문 미확인" else "Scope: parsed within supported subset", ""]
        lines += [f"L{f['line']} [{levels[f['level']]}] {f['code']} {f['message_en']}" for f in result["findings"]]
        if not result["findings"]:
            lines.append("No findings from implemented static checks. This does not guarantee a successful boot.")
        lines += ["", f"Foreground configured wait limits: {result['wait_budget_seconds']:g}s",
                  "Sum of waitfor/reopen limits, NOT measured boot time or a boot-time upper bound.", "", "Execution order:"]
        lines += [f"  L{s['line']} {s['command']} -> {s['resolution'] or ('builtin' if s['kind'] == '내부 명령' else 'unresolved external')}" for s in result["timeline"]]
        lines += ["", "Declarations only: no binaries, host directories, external filesystems, or actual boot tested."]
        return "\n".join(lines)
    lines = [f"QNX BootCheck {VERSION} · {result['file']}", result["coverage"], ""]
    for f in result["findings"]:
        lines.append(f"{f['line']}행 [{f['level']}] {f['code']} {f['message']}")
    if not result["findings"]:
        lines.append("구현된 정적 검사에서 문제를 찾지 못했습니다. 부팅 성공을 보장하지 않습니다.")
    lines += ["", f"전경 대기 제한 합계: {result['wait_budget_seconds']:g}초", result["wait_budget_note"],
              "", "실행 순서:"]
    for step in result["timeline"]:
        where = step["resolution"] or step["kind"]
        lines.append(f"  {step['line']}행 {step['command']} → {where}")
    lines += ["", result["limitations"]]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("buildfile", type=Path, help="검사할 QNX 8.0 부팅 설정 파일")
    parser.add_argument("--json", action="store_true", help="구조화된 결과 출력")
    parser.add_argument("--strict", action="store_true", help="경고도 종료 코드 1로 처리")
    parser.add_argument("--lang", choices=("ko", "en"), default="ko", help="보고서 언어")
    args = parser.parse_args(argv)
    try:
        if args.buildfile.stat().st_size > 2_000_000:
            raise ValueError("입력 크기 제한은 2 MB입니다.")
        result = audit(args.buildfile.read_text(encoding="utf-8"), str(args.buildfile))
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"입력을 읽지 못했습니다: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else text_report(result, args.lang))
    if result["coverage"] == "일부 구문 미확인":
        return 2
    return int(any(f["level"] == "오류" or args.strict for f in result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
