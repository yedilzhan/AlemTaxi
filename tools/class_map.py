"""Карта классов «как есть»: что объявлено в моделях и кто на самом деле работает с их полями.

Читает код модулем ast (без запуска Django) и печатает:
  1) классы моделей: поля, связи, методы поведения;
  2) функции вне классов: какие поля моделей они проверяют в условиях и какие меняют;
  3) подсказки: анемичные классы, поля, которые меняют снаружи,
     функции из разных файлов, проверяющие одни и те же поля (возможно, одно правило в двух местах);
  4) с ключом --mermaid — диаграмму классов Mermaid.

Запуск (все модели и файлы с логикой передаются списком):
    python tools/class_map.py tariffs/models.py drivers/models.py rides/models.py \
        tariffs/services.py drivers/services.py rides/services.py rides/views.py
    python tools/class_map.py --mermaid tariffs/models.py drivers/models.py rides/models.py
"""

import ast
import pathlib
import sys
from collections import defaultdict

RELATIONS = {"ForeignKey": "*..1", "OneToOneField": "1..1", "ManyToManyField": "*..*"}
MIN_FIELDS_ANEMIC = 4  # класс с таким числом полей и без методов считается анемичным
MIN_COMMON_CHECKS = 2  # столько общих проверяемых полей — признак «одного правила»


def parse(path):
    return ast.parse(pathlib.Path(path).read_text(encoding="utf-8"))


# ---------- 1. Классы моделей ----------


def field_kind(item):
    """Вид поля модели (CharField, ForeignKey…) или None, если это не поле."""
    if isinstance(item, ast.Assign) and isinstance(item.value, ast.Call):
        kind = getattr(item.value.func, "attr", "")
        if kind.endswith("Field") or kind in RELATIONS:
            return kind
    return None


def link_target(call):
    """Имя класса, на который указывает связь (первый аргумент ForeignKey)."""
    target = call.args[0]
    return getattr(target, "id", getattr(target, "attr", "?"))


def describe_class(node, path):
    """Поля, связи и методы поведения одного класса."""
    info = {"file": path, "line": node.lineno, "fields": [], "links": [], "behaviour": []}
    for item in node.body:
        kind = field_kind(item)
        if kind:
            name = item.targets[0].id
            info["fields"].append(name)
            if kind in RELATIONS:
                info["links"].append((name, kind, link_target(item.value)))
        elif isinstance(item, ast.FunctionDef) and not item.name.startswith("__"):
            info["behaviour"].append(item.name)
    return info


def model_classes(paths):
    """{имя класса: описание} для всех классов, у которых есть поля модели."""
    described = {
        node.name: describe_class(node, path)
        for path in paths
        for node in parse(path).body
        if isinstance(node, ast.ClassDef)
    }
    return {name: info for name, info in described.items() if info["fields"]}


def field_owners(classes):
    """Поле → класс. Имена, которые есть в нескольких классах (name), пропускаются."""
    owners = defaultdict(set)
    for cls, info in classes.items():
        for field in info["fields"]:
            owners[field].add(cls)
    return {f: next(iter(c)) for f, c in owners.items() if len(c) == 1}


# ---------- 2. Обращения к полям снаружи классов ----------


def is_field(node, owners):
    """obj.поле, где obj — не self: обращение к полю модели снаружи её класса."""
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id != "self"
        and node.attr in owners
    )


def fields_in(nodes, owners):
    return {f"{owners[n.attr]}.{n.attr}" for n in nodes if is_field(n, owners)}


def scan_function(func, owners):
    """Поля моделей, которые функция проверяет (в сравнениях) и меняет (= и .update())."""
    checks, writes = set(), set()
    for node in ast.walk(func):
        if isinstance(node, ast.Compare):
            checks |= fields_in(ast.walk(node), owners)
        elif isinstance(node, ast.Assign):
            writes |= fields_in(node.targets, owners)
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "update":
            writes |= {f"{owners[k.arg]}.{k.arg}" for k in node.keywords if k.arg in owners}
    return checks, writes


def function_access(path, func, owners):
    checks, writes = scan_function(func, owners)
    if not (checks or writes):
        return None
    where = f"{path}:{func.lineno} {func.name}()"
    return {"file": path, "where": where, "name": func.name, "checks": checks, "writes": writes}


def outside_access(paths, owners):
    found = (
        function_access(path, func, owners)
        for path in paths
        for func in parse(path).body
        if isinstance(func, ast.FunctionDef)
    )
    return [item for item in found if item]


# ---------- 3. Отчёт ----------


def print_classes(classes):
    print(f"== Классы моделей: {len(classes)} ==")
    for cls, info in classes.items():
        links = ", ".join(f"{n}→{t} ({RELATIONS[k]})" for n, k, t in info["links"]) or "нет"
        print(f"{cls}  {info['file']}:{info['line']}")
        print(f"  поля ({len(info['fields'])}): {', '.join(info['fields'])}")
        print(f"  связи: {links}")
        print(f"  методы поведения ({len(info['behaviour'])}): {', '.join(info['behaviour']) or 'нет'}")


def print_access(access):
    print("\n== Функции вне классов, работающие с полями моделей ==")
    for a in access:
        print(a["where"])
        if a["checks"]:
            print(f"  проверяет: {', '.join(sorted(a['checks']))}")
        if a["writes"]:
            print(f"  меняет:    {', '.join(sorted(a['writes']))}")


def print_outside_writers(access):
    writers = defaultdict(list)
    for a in access:
        for field in a["writes"]:
            writers[field].append(a["name"])
    for field, funcs in sorted(writers.items()):
        print(f"МЕНЯЮТ СНАРУЖИ   {field}: {len(funcs)} функц. — {', '.join(funcs)}")


def print_same_checks(access):
    for i, a in enumerate(access):
        for b in access[i + 1 :]:
            common = a["checks"] & b["checks"]
            if len(common) >= MIN_COMMON_CHECKS and a["file"] != b["file"]:
                print(f"ОДНО ПРАВИЛО?    {a['name']}() и {b['name']}() проверяют {', '.join(sorted(common))}")


def print_hints(classes, access):
    print("\n== Подсказки ==")
    for cls, info in classes.items():
        if len(info["fields"]) >= MIN_FIELDS_ANEMIC and not info["behaviour"]:
            print(f"АНЕМИЧНЫЙ КЛАСС  {cls}: {len(info['fields'])} полей, 0 методов поведения")
    print_outside_writers(access)
    print_same_checks(access)


def mermaid(classes):
    print("classDiagram")
    for cls, info in classes.items():
        linked = {name for name, _, _ in info["links"]}
        print(f"  class {cls} {{")
        for field in info["fields"]:
            if field not in linked:
                print(f"    {field}")
        for method in info["behaviour"]:
            print(f"    {method}()")
        print("  }")
        for name, kind, target in info["links"]:
            a, b = RELATIONS[kind].split("..")
            print(f'  {cls} "{a}" --> "{b}" {target} : {name}')


def main(args):
    paths = [a for a in args if not a.startswith("--")]
    classes = model_classes(paths)
    if "--mermaid" in args:
        mermaid(classes)
        return
    access = outside_access(paths, field_owners(classes))
    print_classes(classes)
    print_access(access)
    print_hints(classes, access)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
