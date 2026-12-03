import tkinter as tk
from tkinter import messagebox, ttk

from patterns import ControllerFactory
from repository import (
    DatabaseManager,
    SQLiteTourRepository,
    SQLiteUserRepository,
)
from views import GuideView, ModeratorView, TravelerView


class Application:

  def __init__(self, root: tk.Tk):
    self.root = root
    self.root.title("Виртуальная Прогулка — Прототип ЛР №2 (Вариант 12)")
    self.root.geometry("900x580")

    # Infrastructure & Repositories (DI container setup)
    self.db_manager = DatabaseManager("data/walk360.db", "storage/panoramas")
    self.user_repo = SQLiteUserRepository(self.db_manager)
    self.tour_repo = SQLiteTourRepository(self.db_manager)

    # Controllers initialization via Factory pattern
    factory = ControllerFactory(self.user_repo, self.tour_repo)
    self.auth_ctrl = factory.create_auth_controller()
    self.tour_ctrl = factory.create_tour_controller()
    self.mod_ctrl = factory.create_moderation_controller(self.tour_ctrl)
    self.review_ctrl = factory.create_review_controller()
    self.player_ctrl = factory.create_player_controller()

    # Views initialization
    self.view_traveler = TravelerView(self.root, self)
    self.view_guide = GuideView(self.root, self)
    self.view_moderator = ModeratorView(self.root, self)

  def clear_screen(self) -> None:
    for widget in self.root.winfo_children():
      widget.destroy()

  def _route_by_role(self, role: str) -> None:
    if role == "Путешественник":
      self.view_traveler.render()
    elif role == "Гид":
      self.view_guide.start_new_tour()
    else:
      self.view_moderator.render()

  def show_login(self, is_register: bool = False) -> None:
    """Окно 1: Экран авторизации (Вход) и регистрации со стр. 17."""
    self.clear_screen()
    card = tk.Frame(self.root, relief=tk.GROOVE, bd=2, padx=35, pady=25)
    card.place(relx=0.5, rely=0.5, anchor="center")

    tk.Label(
        card,
        text="Виртуальная\nПрогулка",
        font=("Arial", 18, "bold"),
        fg="#4a69bd",
    ).pack(pady=(0, 8))

    mode_title = "Регистрация" if is_register else "Вход в систему"
    tk.Label(card, text=mode_title, font=("Arial", 11, "bold")).pack(
        pady=(0, 12)
    )

    tk.Label(card, text="Email:").pack(anchor="w")
    email_entry = tk.Entry(card, width=30)
    if not is_register:
      email_entry.insert(0, "ilya@walk360.by")
    email_entry.pack(pady=(0, 10))

    tk.Label(card, text="Пароль:").pack(anchor="w")
    pass_entry = tk.Entry(card, width=30, show="*")
    if not is_register:
      pass_entry.insert(0, "123456")
    pass_entry.pack(pady=(0, 10))

    role_box = None
    if is_register:
      tk.Label(card, text="Роль:").pack(anchor="w")
      role_box = ttk.Combobox(
          card,
          values=["Путешественник", "Гид"],
          state="readonly",
          width=27,
      )
      role_box.current(0)
      role_box.pack(pady=(0, 15))

    def handle_submit():
      if is_register:
        ok, msg, user = self.auth_ctrl.register(
            email_entry.get(), pass_entry.get(), role_box.get()
        )
        if not ok or not user:
          messagebox.showerror("Ошибка регистрации", msg)
          return
        messagebox.showinfo("Регистрация", msg)
      else:
        ok, msg, user = self.auth_ctrl.login(
            email_entry.get(), pass_entry.get()
        )
        if not ok or not user:
          messagebox.showerror("Ошибка входа", msg)
          return
      self._route_by_role(user.role)

    btn_text = "Зарегистрироваться" if is_register else "Войти"
    tk.Button(
        card,
        text=btn_text,
        bg="#d5e8d4",
        width=24,
        pady=5,
        command=handle_submit,
    ).pack(pady=(6, 10))

    link_text = (
        "Уже есть аккаунт? Войти"
        if is_register
        else "Нет аккаунта? Зарегистрироваться"
    )
    link = tk.Label(
        card,
        text=link_text,
        fg="#4a69bd",
        cursor="hand2",
        font=("Arial", 9, "underline"),
    )
    link.pack()
    link.bind("<Button-1>", lambda e: self.show_login(not is_register))

    if not is_register:
      hint = (
          "Тестовые аккаунты (пароль 123456):\n"
          "Путешественник: ilya@walk360.by\n"
          "Гид: anna@walk360.by | Модератор: ivan@walk360.by"
      )
      tk.Label(
          card, text=hint, fg="#666666", font=("Arial", 8), justify="left"
      ).pack(pady=(12, 0))

  def main(self) -> None:
    self.show_login(False)
    self.root.mainloop()


if __name__ == "__main__":
  root = tk.Tk()
  app = Application(root)
  app.main()
