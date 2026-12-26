import ast
from .base import BaseRule, DiagnosticFinding


def get_call_name(node: ast.Call) -> str:
    """Shared helper to get a function or method name from an ast.Call."""
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""

FIT_METHODS = {"fit", "fit_transform", "fit_resample"}


def is_test_var(name: str) -> bool:
    """Return True for common test/validation dataset variable names."""
    lower = name.lower()
    return (
        lower in {"test", "val", "valid", "validation"}
        or lower.endswith(("_test", "_val", "_valid"))
        or lower.startswith(("test_", "val_", "valid_"))
    )

# ---------- Rule 1 (your working code, now a plug-in) ----------

class _LeakageVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.split_line: int | None = None
        self.fit_calls: list[tuple[int, str]] = []

    def visit_Call(self, node: ast.Call) -> None:
        call_name = get_call_name(node)
        if call_name == "train_test_split" and self.split_line is None:
            self.split_line = node.lineno
        if call_name in FIT_METHODS:
            self.fit_calls.append((node.lineno, call_name))
        self.generic_visit(node)


class PreSplitLeakageRule(BaseRule):
    def check(self, tree: ast.AST) -> list[DiagnosticFinding]:
        visitor = _LeakageVisitor()
        visitor.visit(tree)

        findings: list[DiagnosticFinding] = []
        if visitor.split_line is not None:
            for line, method_name in visitor.fit_calls:
                if line < visitor.split_line:
                    findings.append(
                        DiagnosticFinding(
                            rule_id="DATA_LEAKAGE_PRE_SPLIT",
                            severity="high",
                            line=line,
                            message=(
                                f"'{method_name}()' called on line {line} "
                                f"before train_test_split() on line {visitor.split_line}."
                            ),
                            suggestion="Split your dataset first, then fit transformers on X_train only.",
                        )
                    )
        return findings


# ---------- Rule 2 (your turn!) ----------

class _RandomStateVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.missing_lines: list[int] = []

    def visit_Call(self, node: ast.Call) -> None:
        call_name = get_call_name(node)

        # TODO 1:
        # If call_name == "train_test_split":
        #   1. Get the keyword argument names: kw_names = [kw.arg for kw in node.keywords]
        #   2. If "random_state" is NOT in kw_names:
        #      append node.lineno to self.missing_lines.
        # Don't forget self.generic_visit(node)!

        if call_name == "train_test_split":               # False for StandardScaler()
            kw_names = [kw.arg for kw in node.keywords]   # Skipped
            if "random_state" not in kw_names:            # Also skipped! No crash.
                self.missing_lines.append(node.lineno)
        self.generic_visit(node)


class MissingRandomStateRule(BaseRule):
    def check(self, tree: ast.AST) -> list[DiagnosticFinding]:
        visitor = _RandomStateVisitor()
        visitor.visit(tree)

        findings: list[DiagnosticFinding] = []
        # TODO 2:
        # Loop over each line in visitor.missing_lines and append a DiagnosticFinding:
        #   rule_id="MISSING_RANDOM_STATE"
        #   severity="medium"
        #   line=line
        #   message=f"'train_test_split()' on line {line} has no random_state set."
        #   suggestion="Pass random_state=42 (or a fixed seed) for reproducible splits."

        for line in visitor.missing_lines:
            findings.append(
                DiagnosticFinding(
                                            rule_id="MISSING_RANDOM_STATE",
                                            severity="medium",
                                            line=line,
                                            message=f"train_test_split() on line {line} has no random_state set",
                                            suggestion="Pass random_state=42 (or a fixed seed) for reproducible splits"
                                        )
            )

        return findings


# ---------- Rule 3: Fitting on test/validation data ----------

class _FitOnTestVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.test_fits: list[tuple[int, str, str]] = []

    def visit_Call(self, node: ast.Call) -> None:
        call_name = get_call_name(node)

        # TODO 2a:
        # If call_name is in FIT_METHODS AND node.args is not empty:
        #   first_arg = node.args[0]
        #   If isinstance(first_arg, ast.Name) AND is_test_var(first_arg.id):
        #     append (node.lineno, call_name, first_arg.id) to self.test_fits
        # Don't forget self.generic_visit(node)!
        if call_name in FIT_METHODS and node.args:
            first_arg = node.args[0]
            if isinstance(first_arg, ast.Name) and is_test_var(first_arg.id):
                self.test_fits.append((node.lineno, call_name, first_arg.id))

        self.generic_visit(node)


class FitOnTestSetRule(BaseRule):
    def check(self, tree: ast.AST) -> list[DiagnosticFinding]:
        visitor = _FitOnTestVisitor()
        visitor.visit(tree)

        findings: list[DiagnosticFinding] = []
        # TODO 2b:
        # Loop over (line, method_name, var_name) in visitor.test_fits
        # and append a DiagnosticFinding:
        #   rule_id="DATA_LEAKAGE_TEST_FIT"
        #   severity="high"
        #   line=line
        #   message=f"'{method_name}()' called on '{var_name}' on line {line}, leaking test data."
        #   suggestion="Fit transformers/models on training data only; call '.transform()' or '.predict()' on test data."

        for line, method_name, var_name in visitor.test_fits:
            findings.append(
                DiagnosticFinding(
                    rule_id="DATA_LEAKAGE_TEST_FIT",
                    severity="high",
                    line=line,
                    message=f"'{method_name}()' called on '{var_name}' on line {line}, leaking test data.",
                    suggestion="Fit transformers/models on training data only; call '.transform()' or '.predict()' on test data"
                )
            )
        return findings
