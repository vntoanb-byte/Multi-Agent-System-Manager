# calculator_operations.py

def add(num1: float, num2: float) -> float:
    """
    Trả về tổng của hai số.

    Args:
        num1 (float): Số thứ nhất.
        num2 (float): Số thứ hai.

    Returns:
        float: Tổng của num1 và num2.
    """
    return num1 + num2


def subtract(num1: float, num2: float) -> float:
    """
    Trả về hiệu của hai số.

    Args:
        num1 (float): Số thứ nhất.
        num2 (float): Số thứ hai.

    Returns:
        float: Hiệu của num1 và num2.
    """
    return num1 - num2


def multiply(num1: float, num2: float) -> float:
    """
    Trả về tích của hai số.

    Args:
        num1 (float): Số thứ nhất.
        num2 (float): Số thứ hai.

    Returns:
        float: Tích của num1 và num2.
    """
    return num1 * num2


def divide(num1: float, num2: float) -> float:
    """
    Trả về thương của hai số.

    Args:
        num1 (float): Số bị chia.
        num2 (float): Số chia.

    Returns:
        float: Thương của num1 và num2.

    Raises:
        ZeroDivisionError: Nếu num2 là 0.
    """
    if num2 == 0:
        raise ZeroDivisionError('Không thể chia cho 0.')
    return num1 / num2