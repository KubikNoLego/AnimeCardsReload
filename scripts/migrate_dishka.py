from __future__ import annotations

import argparse
import difflib
from pathlib import Path

import libcst as cst
from libcst.codemod import CodemodContext
from libcst.codemod.visitors import AddImportsVisitor

HANDLERS_DIR = Path("src/animecards/backend/bot/handlers")

DISHKA_MODULE = "dishka.integrations.aiogram"

ROUTER_EVENTS = {
    "message",
    "edited_message",
    "channel_post",
    "callback_query",
    "inline_query",
    "chosen_inline_result",
    "shipping_query",
    "pre_checkout_query",
    "my_chat_member",
    "chat_member",
    "chat_join_request",
}


def get_imported_services(module: cst.Module) -> set[str]:
    """Возвращает локальные имена импортированных сервисов."""

    class ImportCollector(cst.CSTVisitor):
        def __init__(self) -> None:
            self.services: set[str] = set()

        def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
            if node.module is None:
                return

            module_name = module.code_for_node(node.module)

            allowed_module = (
                module_name == "animecards.backend.services"
                or module_name.startswith("animecards.backend.services.")
                or module_name == "animecards.backend.bot.services"
                or module_name.startswith("animecards.backend.bot.services.")
            )

            if not allowed_module:
                return

            if isinstance(node.names, cst.ImportStar):
                return

            for alias in node.names:
                original_name = module.code_for_node(alias.name)

                if not original_name.endswith("Service"):
                    continue

                local_name = (
                    alias.asname.name.value
                    if alias.asname is not None
                    else original_name
                )

                self.services.add(local_name)

    collector = ImportCollector()
    module.visit(collector)

    return collector.services


def is_router_handler(node: cst.FunctionDef) -> bool:
    """Проверяет, зарегистрирована ли функция как обработчик роутера."""

    for decorator in node.decorators:
        expression = decorator.decorator

        if isinstance(expression, cst.Call):
            expression = expression.func

        if not isinstance(expression, cst.Attribute):
            continue

        if expression.attr.value not in ROUTER_EVENTS:
            continue

        return True

    return False


class DishkaTransformer(cst.CSTTransformer):
    def __init__(self, services: set[str]) -> None:
        self.services = services
        self.changed = False

    def leave_FunctionDef(
        self,
        original_node: cst.FunctionDef,
        updated_node: cst.FunctionDef,
    ) -> cst.FunctionDef:
        if not is_router_handler(original_node):
            return updated_node

        parameters = updated_node.params
        changed_parameters = []

        for parameter in parameters.params:
            annotation = parameter.annotation

            if annotation is None:
                changed_parameters.append(parameter)
                continue

            annotation_value = annotation.annotation

            if not isinstance(annotation_value, cst.Name):
                changed_parameters.append(parameter)
                continue

            service_name = annotation_value.value

            if service_name not in self.services:
                changed_parameters.append(parameter)
                continue

            # Не оборачиваем уже преобразованные зависимости.
            wrapped = cst.Subscript(
                value=cst.Name("FromDishka"),
                slice=[cst.SubscriptElement(slice=cst.Index(value=annotation_value))],
            )

            changed_parameters.append(
                parameter.with_changes(
                    annotation=annotation.with_changes(annotation=wrapped)
                )
            )

            self.changed = True

        if not self.changed:
            return updated_node

        return updated_node.with_changes(
            params=parameters.with_changes(params=changed_parameters)
        )


def migrate_file(path: Path, *, write: bool) -> bool:
    source = path.read_text(encoding="utf-8")
    module = cst.parse_module(source)

    services = get_imported_services(module)

    if not services:
        return False

    transformer = DishkaTransformer(services)
    migrated = module.visit(transformer)

    if not transformer.changed:
        return False

    context = CodemodContext()

    AddImportsVisitor.add_needed_import(
        context,
        DISHKA_MODULE,
        "FromDishka",
    )

    migrated = AddImportsVisitor(context).transform_module(migrated)

    new_source = migrated.code

    if source == new_source:
        return False

    if write:
        path.write_text(new_source, encoding="utf-8")
        print(f"[UPDATED] {path}")
    else:
        print(f"\n[DIFF] {path}")

        diff = difflib.unified_diff(
            source.splitlines(keepends=True),
            new_source.splitlines(keepends=True),
            fromfile=str(path),
            tofile=f"{path} (migrated)",
        )

        print("".join(diff), end="")

    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate aiogram handlers to Dishka.")

    parser.add_argument(
        "--write",
        action="store_true",
        help="Apply changes instead of showing a diff.",
    )

    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Project root directory.",
    )

    args = parser.parse_args()

    handlers_dir = args.root / HANDLERS_DIR

    if not handlers_dir.is_dir():
        raise SystemExit(f"Handlers directory not found: {handlers_dir}")

    files = sorted(handlers_dir.rglob("*.py"))

    changed_count = 0

    for path in files:
        if migrate_file(path, write=args.write):
            changed_count += 1

    print()
    print(f"Files scanned: {len(files)}")
    print(f"Files to migrate: {changed_count}")

    if not args.write:
        print("Dry run: no files were modified.")
        print("Run with --write to apply changes.")


if __name__ == "__main__":
    main()
