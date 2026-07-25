"""
CalculatorTool — 数学计算工具

LLM 在数学计算上天然不擅长（"Tokenizer is not a calculator"）。
通过 CalculatorTool，LLM 可以将数学表达式交由 Python 精确计算，
显著提升涉及数字推理的场景的准确性。

安全考虑:
  使用 ast.literal_eval 配合白名单函数解析表达式，
  比直接 eval() 安全得多，仅允许数学运算和指定函数。
"""

import ast
import math
import operator
from typing import Any, Dict, Union

from app.agent.base_tool import BaseTool


# 安全运算白名单 — 只允许这些操作
_ALLOWED_OPS = {
    # 二元运算符
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    # 一元运算符
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

# 安全函数白名单 — 只允许这些数学函数
_ALLOWED_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "pi": math.pi,
    "e": math.e,
    "floor": math.floor,
    "ceil": math.ceil,
}


def _safe_eval(expr: str) -> Union[float, int]:
    """安全地计算数学表达式

    通过 AST 解析输入，只允许白名单中的操作和函数，
    拒绝任何变量赋值、函数定义、属性访问等危险操作。

    参数:
        expr: 数学表达式字符串

    返回:
        计算结果（int 或 float）

    异常:
        ValueError: 表达式包含不允许的操作
    """
    # 解析表达式为 AST
    tree = ast.parse(expr.strip(), mode="eval")
    node = tree.body

    def _eval(node: ast.AST) -> Any:
        """递归计算 AST 节点"""
        if isinstance(node, ast.Constant):
            # 只允许数字
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError(f"不支持的常量类型: {type(node.value).__name__}")

        elif isinstance(node, ast.UnaryOp):
            op = _ALLOWED_OPS.get(type(node.op))
            if op is None:
                raise ValueError(f"不支持的一元运算符: {type(node.op).__name__}")
            return op(_eval(node.operand))

        elif isinstance(node, ast.BinOp):
            op = _ALLOWED_OPS.get(type(node.op))
            if op is None:
                raise ValueError(f"不支持的二元运算符: {type(node.op).__name__}")
            return op(_eval(node.left), _eval(node.right))

        elif isinstance(node, ast.Name):
            # 处理常量引用，如 pi、e
            if node.id == "pi":
                return math.pi
            if node.id == "e":
                return math.e
            raise ValueError(f"不支持的变量: {node.id}")

        elif isinstance(node, ast.Call):
            func_name = node.func.id if isinstance(node.func, ast.Name) else None
            func = _ALLOWED_FUNCS.get(func_name)
            if func is None:
                raise ValueError(f"不支持的函数: {func_name}")
            args = [_eval(arg) for arg in node.args]
            return func(*args)

        elif isinstance(node, ast.Expression):
            return _eval(node.body)

        else:
            raise ValueError(f"不支持的表达式类型: {type(node).__name__}")

    return _eval(node)


class CalculatorTool(BaseTool):
    """数学计算工具 — 安全地执行数学运算"""

    name: str = "calculator"

    description: str = (
        "执行数学计算并返回精确结果。"
        "支持四则运算(+,-,*,/)、幂运算(**)、取模(%)、三角函数(sin,cos,tan)、"
        "对数(log,log10)、平方根(sqrt)、取整(floor,ceil)等。"
        "当你需要进行数字计算、单位换算、数值验证时使用此工具。"
        "输入：数学表达式字符串；输出：计算结果。"
    )

    parameters: Dict = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "要计算的数学表达式，例如 '3.14 * 2 ** 2'、'sqrt(144) + cos(0)'、'(150 - 30) * 0.8'"
            }
        },
        "required": ["expression"]
    }

    def run(self, expression: str) -> str:
        """安全执行数学计算

        参数:
            expression: 数学表达式字符串

        返回:
            str: 计算结果或错误信息
        """
        try:
            result = _safe_eval(expression)
            # 如果是整数则返回整数形式，避免 '3.0' 这种不美观的输出
            if isinstance(result, float) and result == int(result):
                return str(int(result))
            return str(result)
        except ZeroDivisionError:
            return "错误：除数为零"
        except (ValueError, SyntaxError, TypeError) as e:
            return f"表达式错误：{e}"
        except Exception:
            return "计算失败，请检查表达式是否正确"
