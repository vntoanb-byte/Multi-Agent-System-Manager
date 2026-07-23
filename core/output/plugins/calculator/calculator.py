# plugins/calculator/calculator.py
import tkinter as tk
from tkinter import messagebox

class CalculatorApp:
    """
    Ứng dụng máy tính đơn giản với giao diện đồ họa Tkinter.
    Hỗ trợ các phép toán cộng, trừ, nhân, chia và xử lý lỗi chia cho 0.
    """
    def __init__(self, master):
        self.master = master
        master.title("Máy tính đơn giản")
        master.geometry("300x400") # Kích thước cửa sổ cố định
        master.resizable(False, False) # Không cho phép thay đổi kích thước cửa sổ

        # Biến trạng thái của máy tính
        self.current_expression = "0" # Biểu thức hiện tại đang được nhập hoặc kết quả hiển thị
        self.first_number = None      # Số đầu tiên trong phép toán
        self.operator = ""            # Phép toán hiện tại (+, -, *, /)
        self.is_new_number = True     # Cờ báo hiệu đang nhập số mới (sau phép toán hoặc =)

        # --- Widget hiển thị kết quả/nhập liệu ---
        self.display = tk.Entry(master, width=20, font=("Arial", 24), bd=5, relief="sunken", justify="right")
        self.display.grid(row=0, column=0, columnspan=4, pady=10, padx=10, ipady=10)
        self.display.insert(0, self.current_expression) # Giá trị mặc định ban đầu
        self.display.config(state="readonly") # Không cho phép nhập trực tiếp từ bàn phím

        # --- Bố cục các nút bấm ---
        buttons = [
            ('C', 1, 0), ('CE', 1, 1), ('/', 1, 2), ('*', 1, 3),
            ('7', 2, 0), ('8', 2, 1), ('9', 2, 2), ('-', 2, 3),
            ('4', 3, 0), ('5', 3, 1), ('6', 3, 2), ('+', 3, 3),
            ('1', 4, 0), ('2', 4, 1), ('3', 4, 2),
            ('0', 5, 0), ('.', 5, 1)
        ]

        # Tạo và đặt các nút bấm
        for (text, row, col) in buttons:
            if text == '0':
                button = tk.Button(master, text=text, font=("Arial", 18), width=5, height=2,
                                   command=lambda t=text: self.on_digit_click(t))
                button.grid(row=row, column=col, columnspan=1, sticky="nsew", padx=2, pady=2)
            elif text == '.':
                button = tk.Button(master, text=text, font=("Arial", 18), width=5, height=2,
                                   command=self.on_decimal_click)
                button.grid(row=row, column=col, columnspan=1, sticky="nsew", padx=2, pady=2)
            elif text in ['C', 'CE']:
                button = tk.Button(master, text=text, font=("Arial", 18), width=5, height=2,
                                   command=self.on_clear_click if text == 'C' else self.on_clear_entry_click,
                                   bg="#FF5722", fg="white") # Màu đỏ cam cho nút xóa
                button.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)
            elif text in ['+', '-', '*', '/']:
                button = tk.Button(master, text=text, font=("Arial", 18), width=5, height=2,
                                   command=lambda t=text: self.on_operator_click(t),
                                   bg="#2196F3", fg="white") # Màu xanh cho các phép toán
                button.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)
            else: # Các chữ số 1-9
                button = tk.Button(master, text=text, font=("Arial", 18), width=5, height=2,
                                   command=lambda t=text: self.on_digit_click(t))
                button.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)
        
        # Nút "=" có kích thước lớn hơn
        equals_button = tk.Button(master, text="=", font=("Arial", 18), width=5, height=2,
                                  command=self.on_equals_click, bg="#4CAF50", fg="white") # Màu xanh lá cho nút bằng
        equals_button.grid(row=4, column=3, rowspan=2, sticky="nsew", padx=2, pady=2) # Kéo dài 2 hàng

        # Cấu hình trọng số cho các hàng và cột để các nút giãn nở đều
        for i in range(6): # 6 hàng (0-5)
            master.grid_rowconfigure(i, weight=1)
        for i in range(4): # 4 cột (0-3)
            master.grid_columnconfigure(i, weight=1)

    def update_display(self, value):
        """Cập nhật giá trị hiển thị trên màn hình máy tính."""
        self.display.config(state="normal") # Cho phép chỉnh sửa tạm thời
        self.display.delete(0, tk.END)
        # Định dạng số để tránh hiển thị .0 nếu là số nguyên
        if isinstance(value, float) and value.is_integer():
            self.display.insert(0, str(int(value)))
        else:
            self.display.insert(0, str(value))
        self.display.config(state="readonly") # Khóa lại sau khi cập nhật

    def on_digit_click(self, digit):
        """Xử lý khi người dùng bấm nút số."""
        if self.is_new_number:
            self.current_expression = digit
            self.is_new_number = False
        else:
            if self.current_expression == "0" and digit == "0":
                return # Không thêm số 0 nếu đã có 0
            if self.current_expression == "0" and digit != "0":
                self.current_expression = digit # Thay thế 0 bằng số mới
            else:
                self.current_expression += digit
        self.update_display(self.current_expression)

    def on_decimal_click(self):
        """Xử lý khi người dùng bấm nút dấu thập phân (.)."""
        if self.is_new_number:
            self.current_expression = "0."
            self.is_new_number = False
        elif "." not in self.current_expression:
            self.current_expression += "."
        self.update_display(self.current_expression)

    def on_operator_click(self, op):
        """Xử lý khi người dùng bấm nút phép toán (+, -, *, /)."""
        if self.first_number is None:
            try:
                self.first_number = float(self.current_expression)
            except ValueError:
                self.update_display("Lỗi")
                self.on_clear_click()
                return
        elif not self.is_new_number: # Nếu đã nhập một số sau phép toán trước đó
            self._perform_calculation() # Thực hiện phép tính trước đó
        
        self.operator = op
        self.is_new_number = True
        self.update_display(self.first_number) # Hiển thị số đầu tiên hoặc kết quả trung gian

    def _perform_calculation(self):
        """Thực hiện phép tính dựa trên first_number, operator và current_expression."""
        if self.first_number is None or self.operator == "":
            return

        try:
            second_number = float(self.current_expression)
        except ValueError:
            self.update_display("Lỗi")
            self.on_clear_click()
            return

        result = 0
        if self.operator == '+':
            result = self.first_number + second_number
        elif self.operator == '-':
            result = self.first_number - second_number
        elif self.operator == '*':
            result = self.first_number * second_number
        elif self.operator == '/':
            if second_number == 0:
                self.update_display("Lỗi: Chia cho 0")
                self.on_clear_click()
                return
            result = self.first_number / second_number
        
        # Cập nhật first_number với kết quả để cho phép các phép toán nối tiếp
        self.first_number = result
        self.current_expression = str(result) # Giữ kết quả trong current_expression để hiển thị
        self.update_display(result)
        self.is_new_number = True # Sẵn sàng cho số mới hoặc phép toán tiếp theo

    def on_equals_click(self):
        """Xử lý khi người dùng bấm nút bằng (=)."""
        if self.first_number is None or self.operator == "":
            # Nếu chỉ nhập một số rồi bấm '=', chỉ hiển thị số đó
            if not self.is_new_number:
                self.update_display(self.current_expression)
            return

        self._perform_calculation()
        self.operator = "" # Đặt lại phép toán sau khi bấm bằng
        # self.first_number đã được cập nhật với kết quả
        self.is_new_number = True # Sẵn sàng cho số mới hoặc chuỗi phép toán mới

    def on_clear_click(self):
        """Xử lý khi người dùng bấm nút 'C' (Clear All)."""
        self.current_expression = "0"
        self.first_number = None
        self.operator = ""
        self.is_new_number = True
        self.update_display("0")

    def on_clear_entry_click(self):
        """Xử lý khi người dùng bấm nút 'CE' (Clear Entry)."""
        self.current_expression = "0"
        self.is_new_number = True
        self.update_display("0")

# Khối thực thi chính để khởi chạy ứng dụng
if __name__ == "__main__":
    root = tk.Tk()
    app = CalculatorApp(root)
    root.mainloop()