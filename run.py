"""Выполняет обе тетради в отдельных процессах IPython и сохраняет автономный HTML."""

from pathlib import Path
import os
import sys
import subprocess
import argparse

ROOT = Path(__file__).resolve().parent
NOTEBOOKS = ("01_main_analysis", "02_robustness")
os.environ.update(
    PYTHONUTF8="1",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    MKL_NUM_THREADS="1",
    MPLBACKEND="Agg",
    PYTHONHASHSEED="0",
)
os.environ["PATH"] = (
    str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")
)


def install_if_needed():
    """Запускается из run_windows.cmd в локальном окружении."""
    from importlib.metadata import PackageNotFoundError, version

    if (
        sys.version_info[:2] != (3, 12)
        or Path(sys.prefix).resolve() != (ROOT / ".venv").resolve()
    ):
        raise SystemExit(
            "Для автоматической установки используйте run_windows.cmd с Python 3.12."
        )
    requirements = ROOT / "requirements.txt"
    for line in requirements.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, required = line.strip().split("==")
        try:
            if version(name) == required:
                continue
        except PackageNotFoundError:
            pass
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "--disable-pip-version-check",
                "install",
                "-r",
                str(requirements),
            ],
            check=True,
            cwd=ROOT,
        )
        break


def execute(path):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output
    import nbformat
    from nbconvert import HTMLExporter
    from bs4 import BeautifulSoup
    from traitlets.config import Config

    print(path.name, flush=True)
    nb = nbformat.read(path, as_version=4)
    # Отдельный процесс IPython на каждую тетрадь. Локальные сетевые порты не требуются.
    shell = InteractiveShell.instance()
    shell.ast_node_interactivity = "none"
    os.chdir(path.parent)
    counter = 0
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        counter += 1
        cell.outputs = []
        cell.execution_count = counter
        print(f"  {counter} · {cell.source.splitlines()[0][:64]}", flush=True)
        if "sensitivity.evaluate(" in cell.source:
            print(
                "  Проверка всех лемм. 42 графа по 500 дополнительных разбиений. Это займёт несколько минут.",
                flush=True,
            )
        with capture_output() as result:
            completed = shell.run_cell(cell.source, store_history=False)
        completed.raise_error()
        for name, stream in [("stdout", result.stdout), ("stderr", result.stderr)]:
            if stream:
                cell.outputs.append(
                    nbformat.v4.new_output("stream", name=name, text=stream)
                )
        for obj in result.outputs:
            cell.outputs.append(
                nbformat.v4.new_output(
                    "display_data", data=obj.data, metadata=obj.metadata
                )
            )
    os.chdir(ROOT)
    nbformat.validate(nb)
    path.write_text(nbformat.writes(nb) + "\n", encoding="utf-8", newline="\n")
    cfg = Config()
    cfg.HTMLExporter.exclude_input_prompt = True
    cfg.HTMLExporter.exclude_output_prompt = True
    exporter = HTMLExporter(config=cfg, template_name="lab")
    html, _ = exporter.from_notebook_node(
        nb, resources={"metadata": {"name": nb.metadata["title"]}}
    )
    doc = BeautifulSoup(html, "html.parser")
    doc.html["lang"] = "ru"
    for tag in doc.select('script,link[rel="stylesheet"]'):
        tag.decompose()
    for block in doc.select(".jp-CodeCell .jp-Cell-inputWrapper"):
        details = doc.new_tag("details")
        label = doc.new_tag("summary")
        label.string = "Показать код"
        block.wrap(details)
        details.insert(0, label)
    nav = doc.new_tag("nav")
    for number, heading in enumerate(doc.select("h2"), 1):
        if not heading.get("id"):
            heading["id"] = f"section-{number}"
        link = doc.new_tag("a", href="#" + heading["id"])
        link.string = heading.get_text(strip=True).rstrip("¶")
        nav.append(link)
    if doc.h1:
        doc.h1.find_parent(class_="jp-Cell").insert_after(nav)
    css = doc.new_tag("style")
    css.string = """
    details{margin:4px 12px;width:calc(100% - 24px)}
    summary{color:#1d516d;cursor:pointer;font-size:14px;padding:.4em 0}
    details[open] summary{margin-bottom:5px}
    nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:7px 22px;
        margin:12px;padding:18px 0;border-block:1px solid #d5dedf}
    nav a{font-size:14px;color:#245578;text-decoration:none}
    nav a:hover{text-decoration:underline}
    body{max-width:1180px;margin:0 auto;padding:0 12px}
    .jp-RenderedHTMLCommon p, .jp-MarkdownOutput li{font-size:16px;line-height:1.55;max-width:90ch}
    .jp-RenderedHTMLCommon td {white-space:normal;vertical-align:top}
    .jp-OutputArea-output img{max-width:100%;height:auto;margin:auto;display:block}
    .jp-OutputArea-output{overflow-x:auto}
    @media print{.jp-OutputArea-output img,table{break-inside:avoid}h2,h3{break-after:avoid}}
    """
    doc.head.append(css)
    (ROOT / "html").mkdir(exist_ok=True)
    (ROOT / "html" / (path.stem + ".html")).write_text(
        str(doc), encoding="utf-8", newline="\n"
    )
    print("Готово", path.stem, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", nargs="?", choices=NOTEBOOKS)
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Установить зависимости в .venv при необходимости",
    )
    parser.add_argument(
        "--check", action="store_true", help="Сверить полный комплект после расчёта"
    )
    args = parser.parse_args()
    if args.setup:
        install_if_needed()
    if args.notebook:
        execute(ROOT / "notebooks" / (args.notebook + ".ipynb"))
    else:
        for name in NOTEBOOKS:
            subprocess.run(
                [sys.executable, str(ROOT / "run.py"), name], check=True, cwd=ROOT
            )
    if args.check:
        subprocess.run(
            [sys.executable, str(ROOT / "tests/check.py")], check=True, cwd=ROOT
        )
    if not args.notebook:
        print("Готово. Откройте html/dashboard.html в браузере.")


if __name__ == "__main__":
    main()
