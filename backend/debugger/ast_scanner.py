import ast
from .base import BaseRule, DiagnosticFinding
from .rules import PreSplitLeakageRule, MissingRandomStateRule , FitOnTestSetRule

DEFAULT_RULES: list[BaseRule] = [
    PreSplitLeakageRule(),
    MissingRandomStateRule(),
    FitOnTestSetRule(),
]


def scan_code(
    source_code: str,
    rules: list[BaseRule] | None = None,
) -> list[DiagnosticFinding]:
    """Parse Python source code once and run all registered AST rules."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError as e:
        return [
            DiagnosticFinding(
                rule_id="SYNTAX_ERROR",
                severity="error",
                line=e.lineno or 0,
                message=str(e.msg),
                suggestion="Fix the Python syntax error.",
            )
        ]

    active_rules = rules if rules is not None else DEFAULT_RULES
    findings: list[DiagnosticFinding] = []

    # TODO 3:
    # Loop over each rule in active_rules, call rule.check(tree),
    # and add its results into findings.
    # Tip: use findings.extend(...) instead of append(...) because rule.check(tree) returns a list!

    for rule in active_rules:
        result = rule.check(tree)
        findings.extend(result)

    return findings


if __name__ == "__main__":
    buggy_script = """
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)
X_train, X_test, y_train, y_test = train_test_split(X_scaled, y,random_state=42, test_size=0.2)
"""

    clean_script = """
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_test = scaler.transform(X_test)
"""

    print("Buggy script findings:")
    for f in scan_code(buggy_script):
        print(" ", f)

    print("Clean script findings:", scan_code(clean_script))
