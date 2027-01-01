#!/usr/bin/env python3
"""Verify the LineageOS 24.0 manifest and, optionally, the checked-out sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "8600a0a3b8ec27d0d4b4cf228bb5ecf4715d1946"
LINEAGE = "refs/heads/lineage-24.0"
ARKUI = "refs/heads/arkui-17.0"
AOSP = "refs/tags/android-17.0.0_r1"
# Only reviewed replacements of upstream entries are allowed. Expected upstream
# groups are listed explicitly so any change to upstream groups/linkfiles fails
# verification instead of being silently dropped.
DOWNSTREAM = {
    "frameworks/base": ("android_frameworks_base", "pdk-cw-fs,pdk-fs,sysui-studio"),
    "packages/apps/Settings": ("android_packages_apps_Settings", "pdk-fs,pdk-cw-tvc,sysui-studio"),
    "packages/apps/SetupWizard": ("android_packages_apps_SetupWizard", None),
    "packages/overlays/Lineage": ("android_packages_overlays_Lineage", None),
    "vendor/lineage": ("android_vendor_lineage", None),
    "vendor/arkui": ("android_vendor_arkui", None),
}
SNIPPETS = ["snippets/lineage.xml", "snippets/arkui.xml", "snippets/arkui-extras.xml"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def upstream(name):
    return ET.fromstring(subprocess.check_output(
        ["git", "show", f"{BASE}:{name}"], cwd=ROOT))


def signature(node):
    # Account for groups, copyfile/linkfile and other nested elements, but not formatting.
    return node.tag, sorted(node.attrib.items()), [signature(child) for child in node]


def check(upstream_only=False):
    manifest = ET.parse(ROOT / "default.xml").getroot()
    require([i.get("name") for i in manifest.findall("include")] == SNIPPETS,
            "错误的 include 顺序或缺少清单片段")
    # file:// initialization would resolve upstream's '..' against the local disk.
    expected = upstream("default.xml")
    expected.find("remote[@name='github']").set("fetch", "https://github.com")
    for name in SNIPPETS[1:]:
        ET.SubElement(expected, "include", name=name)
    require(signature(manifest) == signature(expected), "default.xml 已偏离冻结的 LineageOS 基线")
    lineage, arkui, extras = [ET.parse(ROOT / name).getroot() for name in SNIPPETS]
    require(signature(lineage) == signature(upstream(SNIPPETS[0])), "lineage.xml 有非上游改动")
    projects = manifest.findall("project") + lineage.findall("project")
    paths = {p.get("path"): p for p in projects}
    require(len(paths) == len(projects), "清单包含重复路径")
    if upstream_only:
        print(f"已核对上游基线 {BASE[:12]} · {len(paths)} 个项目")
        return
    remote = ET.fromstring(
        '<manifest><remote name="arkui" fetch="https://github.com" '
        'pushurl="ssh://git@github.com" revision="refs/heads/arkui-17.0"/></manifest>')
    for path, (name, groups) in DOWNSTREAM.items():
        if path != "vendor/arkui":
            base_attrs = {"path": path, "name": f"LineageOS/{name}"}
            if groups is not None:
                base_attrs["groups"] = groups
            base = ET.Element("project", **base_attrs)
            require(path in paths and signature(paths[path]) == signature(base),
                    f"{path} 上游声明已变化，请重新评审替换规则")
            ET.SubElement(remote, "remove-project", name=base.get("name"), path=path)
        else:
            require(path not in paths, f"{path} 与上游冲突")
        proj_attrs = {"path": path, "name": f"ArkUI-Project/{name}", "remote": "arkui"}
        if groups is not None:
            proj_attrs["groups"] = groups
        paths[path] = ET.SubElement(remote, "project", **proj_attrs)
    require(signature(arkui) == signature(remote) and signature(extras) == signature(ET.Element("manifest")),
            "下游清单与审核过的项目、替换规则或可选依赖不符")
    require(manifest.find("default").get("revision") == LINEAGE and
            manifest.find("remote[@name='aosp']").get("revision") == AOSP and
            arkui.find("remote").get("revision") == ARKUI, "版本不匹配")
    print(f"基线 {BASE[:12]} · 有效声明 {len(paths)} 个 · ArkUI 项目 {len(DOWNSTREAM)} · 额外项目 0")
    # The three nondefault projects in this baseline are Darwin-only prebuilts.
    return {path: project.get("name") for path, project in paths.items()
            if "notdefault" not in project.get("groups", "").split(",")}


def check_source(source, paths):
    require((source / ".repo/manifest.xml").is_file(), "缺少已初始化的 Repo 工作区")
    require(not list((source / ".repo/local_manifests").glob("*.xml")), "基线验证不允许本地机型清单")
    require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=source / ".repo/manifests"),
            "Repo 内部清单存在本地改动")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True)
    active = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source / ".repo/manifests", text=True)
    require(active == revision, "工作区使用的清单提交与本仓库不一致")
    effective = ET.fromstring(subprocess.check_output(["repo", "manifest"], cwd=source))
    selected = effective.findall("project")
    actual = {p.get("path", p.get("name")): p.get("name") for p in selected}
    require(len(selected) == len(paths) and actual == paths, "Repo 解析结果与 Linux 基线不一致")
    require(effective.find("default").get("revision") == LINEAGE and
            effective.find("remote[@name='github']").get("fetch") == "https://github.com" and
            effective.find("remote[@name='aosp']").get("revision") == AOSP, "实际拉取地址或基线有误")
    remote = effective.find("remote[@name='arkui']")
    require(remote is not None and remote.get("fetch") == "https://github.com"
            and remote.get("revision") == ARKUI, "ArkUI 远端不匹配")
    for project in selected:
        if project.get("path") in DOWNSTREAM:
            require(project.get("remote") == "arkui" and project.get("revision", ARKUI) == ARKUI,
                    f"{project.get('path')} 下游引用错误")
    print(f"Repo 展开 {len(selected)} 个项目 · 清单提交 {active.strip()[:12]}")


def check_worktrees(source, paths, lockfile):
    """Compare actual HEADs with both Repo's symbolic manifest refs and a pinned snapshot."""
    pinned = ET.parse(lockfile).findall("project")
    revisions = {p.get("path", p.get("name")): p.get("revision") for p in pinned}
    require(len(pinned) == len(paths) and revisions.keys() == paths.keys() and all(
        paths[p.get("path", p.get("name"))] == p.get("name") for p in pinned),
        "锁定清单的项目集合不匹配")

    def inspect(path):
        directory = source / path
        if not (directory / ".git").exists():
            return f"{path} 未检出"

        def git(*args):
            return subprocess.check_output(["git", "--no-optional-locks", *args],
                                           cwd=directory, text=True).strip()

        if git("rev-parse", "HEAD") != revisions[path]:
            return f"{path} 与锁定提交不一致"
        if not git("for-each-ref", "--points-at=HEAD", "--format=%(refname)", "refs/remotes/m/"):
            return f"{path} 偏离当前清单引用"
        if git("status", "--porcelain"):
            return f"{path} 存在本地变动"
        return None

    with ThreadPoolExecutor(max_workers=len(os.sched_getaffinity(0))) as pool:
        errors = [message for message in pool.map(inspect, sorted(paths)) if message]
    require(not errors, "\n".join(errors))
    print(f"已核对 {len(paths)} 个工作树 · 提交、清单引用与快照一致 · 无本地改动")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="同时验证已初始化工作区的实际清单")
    parser.add_argument("--lock", type=Path, help="配合 --source 核对 repo manifest -r 快照及工作树")
    parser.add_argument("--upstream-only", action="store_true", help="单独检查冻结的上游清单")
    parser.add_argument("--check-refs", action="store_true", help="联网检查两个上游基准引用和全部下游分支")
    args = parser.parse_args()
    if args.lock and not args.source:
        parser.error("--lock 需要同时指定 --source")
    if args.upstream_only and (args.source or args.check_refs):
        parser.error("--upstream-only 请单独使用")
    paths = check(args.upstream_only)
    if args.source:
        check_source(args.source.resolve(), paths)
        if args.lock:
            check_worktrees(args.source.resolve(), paths, args.lock)
    if args.check_refs:
        refs = [("https://github.com/LineageOS/android.git", LINEAGE),
                ("https://android.googlesource.com/platform/manifest", AOSP)]
        refs.extend((f"https://github.com/ArkUI-Project/{name}.git", ARKUI)
                    for name, _ in DOWNSTREAM.values())
        for url, ref in refs:
            subprocess.run(["git", "ls-remote", "--exit-code", "--refs", url, ref], cwd=ROOT,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, check=True, timeout=90)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ET.ParseError, subprocess.SubprocessError) as error:
        sys.exit(f"清单检查失败，{error}")
