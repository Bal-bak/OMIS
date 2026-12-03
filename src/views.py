from abc import ABC, abstractmethod
from pathlib import Path
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING

try:
  from PIL import Image, ImageTk
  HAS_PIL = True
except ImportError:
  HAS_PIL = False

from model import Guide, Marker, Panorama, Tour, Traveler
from patterns import (
    AddMarkerCommand,
    AddPanoramaCommand,
    AttachAudioCommand,
    CommandHistory,
    RemoveMarkerCommand,
)

if TYPE_CHECKING:
  from main import Application


class ViewInterface(ABC):

  @abstractmethod
  def render(self) -> None:
    pass


class TravelerView(ViewInterface):
  """Окно 2 (Каталог туров), Окно 3 (Виртуальный плеер) и Форма отзыва."""

  def __init__(self, root: tk.Tk, app: "Application"):
    self.root = root
    self.app = app
    self.search_query = ""
    self.filter_country = ""
    self.filter_city = ""
    self.selected_categories: dict[str, tk.BooleanVar] = {}
    self.audio_playing = True
    self.show_marker = True
    self.current_page = 1
    self.yaw_angle: float = 0.0
    self._pano_img_ref = None

  def render(self) -> None:
    self.open_catalog()
  def open_catalog(self) -> None:
    self.app.clear_screen()
    top = tk.Frame(self.root, bg="#dce6f7", pady=10, padx=15)
    top.pack(fill=tk.X)
    tk.Label(
        top,
        text="ЛОГОТИП | Виртуальная Прогулка",
        bg="#dce6f7",
        font=("Arial", 11, "bold"),
    ).pack(side=tk.LEFT)

    search_entry = tk.Entry(top, width=28)
    search_entry.insert(0, self.search_query)
    search_entry.pack(side=tk.LEFT, padx=(20, 5))

    tk.Button(top, text="Выход", command=self.app.show_login).pack(side=tk.RIGHT)
    tk.Label(
        top,
        text=f"Профиль: {self.app.auth_ctrl.current_user.id}",
        bg="#dce6f7",
    ).pack(side=tk.RIGHT, padx=10)

    body = tk.Frame(self.root, padx=15, pady=12)
    body.pack(fill=tk.BOTH, expand=True)

    filters = tk.LabelFrame(body, text="ФИЛЬТРЫ", padx=10, pady=10, width=210)
    filters.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 15))

    tk.Label(filters, text="Государство:").pack(anchor="w")
    country_entry = tk.Entry(filters, width=20)
    country_entry.insert(0, self.filter_country)
    country_entry.pack(anchor="w", pady=(0, 6))

    tk.Label(filters, text="Город:").pack(anchor="w")
    city_entry = tk.Entry(filters, width=20)
    city_entry.insert(0, self.filter_city)
    city_entry.pack(anchor="w", pady=(0, 8))

    tk.Label(filters, text="Категория:").pack(anchor="w")
    categories = ["Замки", "Музеи", "Парки", "Памятники"]
    if not self.selected_categories:
      self.selected_categories = {c: tk.BooleanVar(value=False) for c in categories}

    for category in categories:
      tk.Checkbutton(
          filters, text=category, variable=self.selected_categories[category]
      ).pack(anchor="w")

    def apply_filters():
      self.search_query = search_entry.get()
      self.filter_country = country_entry.get()
      self.filter_city = city_entry.get()
      self.current_page = 1
      self.open_catalog()

    tk.Button(top, text="Найти", command=apply_filters).pack(side=tk.LEFT)
    tk.Button(
        filters, text="Применить", bg="#d5e8d4", command=apply_filters
    ).pack(fill=tk.X, pady=(12, 4))

    cards_area = tk.Frame(body)
    cards_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    tk.Label(
        cards_area, text="Каталог доступных туров", font=("Arial", 13, "bold")
    ).pack(anchor="w", pady=(0, 8))

    active_cats = [cat for cat, var in self.selected_categories.items() if var.get()]
    all_published = self.app.tour_ctrl.search_tours(
        self.search_query, self.filter_country, self.filter_city, active_cats
    )

    per_page = 3
    total_pages = max(1, (len(all_published) + per_page - 1) // per_page)
    if self.current_page > total_pages:
      self.current_page = total_pages

    start_idx = (self.current_page - 1) * per_page
    page_tours = all_published[start_idx : start_idx + per_page]

    if not page_tours:
      tk.Label(
          cards_area, text="Туры по заданным фильтрам не найдены.", fg="#666666"
      ).pack(pady=20)

    for tour in page_tours:
      card = tk.Frame(cards_area, relief=tk.GROOVE, bd=2, padx=12, pady=8)
      card.pack(fill=tk.X, pady=4)
      tk.Label(
          card, text="[ Изображение 360° ]", bg="#e1d5e7", width=22, height=3
      ).pack(side=tk.LEFT, padx=(0, 15))
      info = tk.Frame(card)
      info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
      tk.Label(info, text=tour.title, font=("Arial", 11, "bold")).pack(anchor="w")
      tk.Label(
          info,
          text=(
              f"★ {tour.get_average_rating()} ({len(tour.reviews)} отзывов) | "
              f"{tour.country}, {tour.city} | {tour.price}"
          ),
      ).pack(anchor="w", pady=2)
      tk.Button(
          info,
          text="Смотреть",
          bg="#dae8fc",
          width=14,
          command=lambda t=tour: self.open_player(t),
      ).pack(anchor="w")

    nav_frame = tk.Frame(cards_area)
    nav_frame.pack(side=tk.BOTTOM, pady=5)

    def go_page(p: int):
      self.current_page = p
      self.open_catalog()

    for p in range(1, total_pages + 1):
      is_active = p == self.current_page
      tk.Button(
          nav_frame,
          text=str(p),
          width=3,
          bg="#4a69bd" if is_active else "#e0e0e0",
          fg="white" if is_active else "black",
          font=("Arial", 9, "bold" if is_active else "normal"),
          command=lambda page=p: go_page(page),
      ).pack(side=tk.LEFT, padx=3)

  def _load_panorama_image(self, file_url: str, target_h: int):
    path = Path(file_url.replace("\\", "/"))
    if not path.is_file():
      return None
    try:
      if HAS_PIL:
        img = Image.open(path)
        ratio = target_h / max(1, img.height)
        new_w = max(900, int(img.width * ratio))
        img = img.resize((new_w, target_h), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)
      elif path.suffix.lower() in (".png", ".gif"):
        return tk.PhotoImage(file=str(path))
    except Exception:
      return None
    return None
  def open_player(self, tour: Tour, restart: bool = True) -> None:
    """Окно 3: Виртуальный плеер с вращением 360° мышкой (стр. 3 и 19)."""
    if restart:
      self.app.player_ctrl.start_tour(tour)
      self.show_marker = True
      self.yaw_angle = 0.0
    self.app.clear_screen()

    pano = self.app.player_ctrl.get_current_panorama()
    pano_idx = self.app.player_ctrl.current_pano_index + 1
    total_panos = len(tour.panoramas)

    header = tk.Frame(self.root, bg="#1a1a1a", pady=10, padx=15)
    header.pack(fill=tk.X)
    tk.Button(
        header, text="◄ Назад", command=self.open_catalog, bg="#333333", fg="white"
    ).pack(side=tk.LEFT)
    tk.Label(
        header,
        text=f"{tour.title} ({pano_idx}/{total_panos}: {pano.title if pano else ''})",
        bg="#1a1a1a",
        fg="white",
        font=("Arial", 11, "bold"),
    ).pack(side=tk.LEFT, padx=20)

    angle_lbl = tk.Label(
        header,
        text=f"Обзор: {int(self.yaw_angle)}° (тяните мышью)",
        bg="#1a1a1a",
        fg="#a3c6ff",
        font=("Arial", 10),
    )
    angle_lbl.pack(side=tk.RIGHT)

    canvas = tk.Canvas(self.root, bg="#222222", highlightthickness=0, cursor="fleur")
    canvas.pack(fill=tk.BOTH, expand=True)

    self._pano_img_ref = (
        self._load_panorama_image(pano.file_url, 460) if pano else None
    )
    img_width = self._pano_img_ref.width() if self._pano_img_ref else 1440

    def redraw_scene():
      if not canvas.winfo_exists():
        return
      canvas.delete("pano_layer")
      cw = max(900, canvas.winfo_width())
      ch = max(440, canvas.winfo_height())
      offset_x = int((self.yaw_angle / 360.0) * img_width) % img_width

      if self._pano_img_ref:
        x1 = -offset_x
        while x1 < cw:
          canvas.create_image(
              x1, 0, anchor="nw", image=self._pano_img_ref, tags="pano_layer"
          )
          x1 += img_width
      else:
        canvas.create_text(
            cw // 2,
            ch // 2,
            text=f"[ 360° ПАНОРАМА: {pano.title if pano else ''} ]",
            fill="white",
            font=("Arial", 16, "bold"),
            tags="pano_layer",
        )

      for idx, (marker, marker_btn, info_box) in enumerate(marker_widgets):
        marker_screen_x = (
            ((marker.yaw - self.yaw_angle) % 360.0) / 360.0 * img_width
        )
        marker_screen_y = 35 + int(
            max(0.0, min(1.0, marker.pitch)) * max(0, ch - 220)
        )
        if 20 <= marker_screen_x <= cw - 40:
          marker_btn.place(x=int(marker_screen_x), y=marker_screen_y)
          if active_marker["index"] == idx and self.show_marker:
            info_box.place(
                x=max(10, min(int(marker_screen_x), cw - 290)),
                y=marker_screen_y + 37,
            )
          else:
            info_box.place_forget()
        else:
          marker_btn.place_forget()
          info_box.place_forget()

    drag_state = {"last_x": 0}

    def on_mouse_down(event):
      drag_state["last_x"] = event.x

    def on_mouse_drag(event):
      dx = event.x - drag_state["last_x"]
      drag_state["last_x"] = event.x
      self.yaw_angle = (self.yaw_angle - dx * 0.35) % 360.0
      angle_lbl.config(text=f"Обзор: {int(self.yaw_angle)}° (тяните мышью)")
      redraw_scene()

    canvas.bind("<ButtonPress-1>", on_mouse_down)
    canvas.bind("<B1-Motion>", on_mouse_drag)
    canvas.bind("<Configure>", lambda e: redraw_scene())

    markers = list(pano.markers) if pano else []
    marker_widgets = []
    active_marker = {"index": None}

    def make_marker_toggle(index: int):
      def toggle():
        if active_marker["index"] == index and self.show_marker:
          self.show_marker = False
        else:
          self.show_marker = True
          active_marker["index"] = index
        redraw_scene()

      return toggle

    for idx, marker in enumerate(markers):
      marker_btn = tk.Button(
          canvas,
          text=str(idx + 1),
          font=("Arial", 9, "bold"),
          bg="white",
          fg="#1a1a1a",
          padx=4,
          pady=0,
          command=make_marker_toggle(idx),
      )
      info_box = tk.Frame(
          canvas, bg="white", padx=12, pady=10, relief=tk.RAISED, bd=1
      )
      tk.Label(
          info_box,
          text=f"Метка {idx + 1} — {pano.title if pano else ''}",
          bg="white",
          font=("Arial", 10, "bold"),
      ).pack(anchor="w")
      tk.Label(
          info_box,
          text=marker.text,
          bg="white",
          wraplength=260,
          justify="left",
      ).pack(anchor="w", pady=4)
      marker_widgets.append((marker, marker_btn, info_box))

    if total_panos > 1:

      def go_next_pano():
        self.app.player_ctrl.next_panorama()
        self.open_player(tour, restart=False)

      tk.Button(
          canvas,
          text="Перейти в следующую локацию ➔",
          bg="#dae8fc",
          padx=10,
          pady=5,
          command=go_next_pano,
      ).place(relx=0.5, rely=0.86, anchor="center")

    footer = tk.Frame(self.root, bg="#1a1a1a", pady=10, padx=15)
    footer.pack(fill=tk.X)
    audio_status = "Вкл" if self.audio_playing else "Пауза"
    tk.Label(
        footer, text=f"🎧 Аудиогид: {audio_status}", bg="#1a1a1a", fg="white"
    ).pack(side=tk.LEFT)

    def toggle_audio():
      self.audio_playing = not self.audio_playing
      self.open_player(tour, restart=False)

    tk.Button(
        footer,
        text="▶ / ❚❚",
        bg="#333333",
        fg="white",
        font=("Arial", 11),
        command=toggle_audio,
    ).pack(side=tk.LEFT, expand=True)
    tk.Button(
        footer,
        text="Завершить",
        bg="#f8cecc",
        width=14,
        command=lambda: self.open_review_form(tour),
    ).pack(side=tk.RIGHT)

    self.root.after(30, redraw_scene)
  def open_review_form(self, tour: Tour) -> None:
    """Переход из состояния 'Виртуальный плеер' в 'Форма отзыва'."""
    self.app.clear_screen()
    frame = tk.Frame(self.root, padx=30, pady=30)
    frame.pack(expand=True)

    tk.Label(
        frame, text=f"Оцените тур «{tour.title}»", font=("Arial", 14, "bold")
    ).pack(pady=10)
    rating_var = tk.IntVar(value=5)
    tk.Spinbox(frame, from_=1, to=5, textvariable=rating_var, width=5).pack(pady=5)
    comment_entry = tk.Entry(frame, width=40)
    comment_entry.insert(0, "Отличная экскурсия!")
    comment_entry.pack(pady=10)

    def submit_review():
      current = self.app.auth_ctrl.current_user
      traveler = current if isinstance(current, Traveler) else Traveler(current.id)
      self.app.review_ctrl.add_review(
          tour, traveler, rating_var.get(), comment_entry.get()
      )
      messagebox.showinfo(
          "Отзыв", "Спасибо! Ваш отзыв сохранён, рейтинг обновлён.", parent=self.root
      )
      self.open_catalog()

    tk.Button(frame, text="Отправить отзыв", bg="#d5e8d4", command=submit_review).pack(
        pady=5
    )
    tk.Button(frame, text="Пропустить", command=self.open_catalog).pack()


class GuideView(ViewInterface):
  """Окно 4: Студия автора (Для Гида) с интерактивной 360° рабочей областью."""

  def __init__(self, root: tk.Tk, app: "Application"):
    self.root = root
    self.app = app
    self.draft_panoramas: list[Panorama] = []
    self.selected_pano_idx: int = 0
    self.selected_marker_idx: int = 0
    self.cmd_history = CommandHistory()
    self.yaw_angle: float = 0.0
    self._editor_img_ref = None
    self.editing_tour: Tour | None = None
    self.marker_mode: bool = False

  def render(self) -> None:
    self.app.clear_screen()
    top = tk.Frame(self.root, bg="#ffe6cc", pady=10, padx=15)
    top.pack(fill=tk.X)
    title_text = f"Студия автора ({self.app.auth_ctrl.current_user.id})"
    if self.editing_tour:
      title_text += f" — доработка: {self.editing_tour.title}"
    tk.Label(
        top,
        text=title_text,
        bg="#ffe6cc",
        font=("Arial", 12, "bold"),
    ).pack(side=tk.LEFT)
    tk.Button(top, text="Выход", command=self.app.show_login).pack(side=tk.RIGHT)
    tk.Button(top, text="Новый тур", command=self.start_new_tour).pack(
        side=tk.RIGHT, padx=6
    )

    rejected = [
        t
        for t in self.app.tour_ctrl.tours
        if t.status == "NEEDS_REVISION"
        and t.author.id == self.app.auth_ctrl.current_user.id
    ]
    if rejected:
      warn = tk.Frame(self.root, bg="#f8cecc", padx=15, pady=6)
      warn.pack(fill=tk.X)
      last = rejected[-1]
      tk.Label(
          warn,
          text=f"⚠ Возвращён тур «{last.title}». Замечание: {last.moderation_comment}",
          bg="#f8cecc",
          font=("Arial", 9, "bold"),
      ).pack(side=tk.LEFT, fill=tk.X, expand=True)
      tk.Button(
          warn,
          text="Доработать",
          bg="#fff2cc",
          command=lambda t=last: self.edit_tour(t),
      ).pack(side=tk.RIGHT, padx=(10, 0))

    main_area = tk.Frame(self.root, padx=10, pady=10)
    main_area.pack(fill=tk.BOTH, expand=True)

    left = tk.LabelFrame(main_area, text="Список панорам", padx=10, pady=10)
    left.pack(side=tk.LEFT, fill=tk.Y)

    for idx, pano in enumerate(self.draft_panoramas):
      bg_color = "#dae8fc" if idx == self.selected_pano_idx else "#f0f0f0"
      tk.Button(
          left,
          text=f"[{pano.title}]",
          bg=bg_color,
          width=18,
          pady=5,
          command=lambda i=idx: self._select_pano(i),
      ).pack(pady=3)

    if not self.draft_panoramas:
      tk.Label(
          left,
          text="Панорам пока нет.\nНажмите «+ Загрузить».",
          fg="#666666",
          justify="left",
      ).pack(pady=8)

    def add_panorama():
      file_path = filedialog.askopenfilename(
          title="Выберите 360° панораму",
          filetypes=[("Изображения", "*.png *.jpg *.jpeg *.gif")],
          parent=self.root,
      )
      num = len(self.draft_panoramas) + 1
      saved_url = f"storage/panoramas/pano_{num}.png"
      if file_path:
        src = Path(file_path)
        dest_dir = Path("storage/panoramas")
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"custom_{num}_{src.name}"
        shutil.copy2(src, dest)
        saved_url = str(dest)

      new_p = Panorama(f"Панорама {num}", "Описание локации", False, saved_url)
      self.cmd_history.execute_command(
          AddPanoramaCommand(self.draft_panoramas, new_p)
      )
      self._persist_if_editing()
      self.selected_pano_idx = len(self.draft_panoramas) - 1
      self.yaw_angle = 0.0
      self.render()

    tk.Button(left, text="+ Загрузить", bg="#d5e8d4", command=add_panorama).pack(
        pady=10
    )
    if self.draft_panoramas:
      self.selected_pano_idx = min(
          self.selected_pano_idx, len(self.draft_panoramas) - 1
      )
      current_pano = self.draft_panoramas[self.selected_pano_idx]
    else:
      self.selected_pano_idx = 0
      current_pano = None
    if current_pano and current_pano.markers:
      self.selected_marker_idx = min(
          self.selected_marker_idx, len(current_pano.markers) - 1
      )
    else:
      self.selected_marker_idx = 0

    right = tk.LabelFrame(
        main_area, text="Инспектор и Карточка тура", padx=10, pady=8
    )
    right.pack(side=tk.RIGHT, fill=tk.Y)

    editor_canvas = tk.Canvas(
        main_area, bg="#333333", highlightthickness=0, cursor="fleur"
    )
    editor_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

    self._editor_img_ref = (
        self.app.view_traveler._load_panorama_image(current_pano.file_url, 430)
        if current_pano
        else None
    )
    iw = self._editor_img_ref.width() if self._editor_img_ref else 900

    def draw_editor():
      if not editor_canvas.winfo_exists():
        return
      editor_canvas.delete("all")
      cw = max(420, editor_canvas.winfo_width())
      ch = max(400, editor_canvas.winfo_height())
      if current_pano is None:
        editor_canvas.create_text(
            cw // 2,
            ch // 2 - 20,
            text="[ Панорама не загружена ]",
            fill="white",
            font=("Arial", 13, "bold"),
        )
        editor_canvas.create_text(
            cw // 2,
            ch // 2 + 12,
            text="Нажмите «+ Загрузить» в левой колонке",
            fill="#a3c6ff",
            font=("Arial", 10),
        )
        editor_canvas.create_rectangle(
            0, ch - 68, cw, ch, fill="#1a1a1a", outline=""
        )
        editor_canvas.create_text(
            10,
            ch - 34,
            anchor="w",
            text="Панорам нет. Загрузите изображение, чтобы добавить метки и аудио.",
            fill="#ffe6cc",
            font=("Arial", 9),
            width=cw - 20,
        )
        return
      ox = int((self.yaw_angle / 360.0) * iw) % iw

      if self._editor_img_ref:
        x1 = -ox
        while x1 < cw:
          editor_canvas.create_image(
              x1, 0, anchor="nw", image=self._editor_img_ref
          )
          x1 += iw
      else:
        editor_canvas.create_text(
            cw // 2,
            ch // 2 - 20,
            text=f"[ Рабочая область: {current_pano.title} ]",
            fill="white",
            font=("Arial", 12, "bold"),
        )

      for idx, marker in enumerate(current_pano.markers):
        mx = ((marker.yaw - self.yaw_angle) % 360.0) / 360.0 * iw
        marker_y = 40 + int(
            max(0.0, min(1.0, marker.pitch)) * max(40, ch - 120)
        )
        if 15 <= mx <= cw - 25:
          selected = idx == self.selected_marker_idx
          editor_canvas.create_oval(
              mx - 13,
              marker_y - 13,
              mx + 13,
              marker_y + 13,
              fill="#ffe6cc" if selected else "white",
              outline="#e67e22" if selected else "#4a69bd",
              width=3 if selected else 2,
          )
          editor_canvas.create_text(
              mx,
              marker_y,
              text=str(idx + 1),
              fill="#1a1a1a",
              font=("Arial", 9, "bold"),
          )

      editor_canvas.create_rectangle(
          0, ch - 68, cw, ch, fill="#1a1a1a", outline=""
      )
      mode_hint = (
          " | РЕЖИМ: кликайте по панораме, чтобы добавлять метки"
          if self.marker_mode
          else ""
      )
      marker_info = (
          "ЛКМ по метке — описание, ПКМ — удаление"
          if current_pano.markers
          else "Меток нет"
      )
      status_text = (
          f"Обзор: {int(self.yaw_angle)}° (тяните мышью){mode_hint} | "
          f"Аудио: {'Да' if current_pano.has_audio else 'Нет'} | "
          f"Всего меток: {len(current_pano.markers)}\n{marker_info}"
      )
      editor_canvas.create_text(
          10,
          ch - 34,
          anchor="w",
          text=status_text,
          fill="#ffe6cc",
          font=("Arial", 9),
          width=cw - 20,
      )

    def add_marker_at(yaw: float, pitch: float | None = None) -> bool:
      if current_pano is None:
        return False
      text = simpledialog.askstring(
          "Новая интерактивная метка",
          "Введите текст информационной справки:",
          initialvalue="",
          parent=self.root,
      )
      if text is None or not text.strip():
        return False
      marker = Marker(
          text.strip(), yaw, 0.15 if pitch is None else pitch
      )
      self.cmd_history.execute_command(
          AddMarkerCommand(current_pano, marker)
      )
      self._persist_if_editing()
      self.selected_marker_idx = len(current_pano.markers) - 1
      return True

    def marker_at(x: int, y: int):
      if current_pano is None:
        return None
      cw = max(420, editor_canvas.winfo_width())
      ch = max(400, editor_canvas.winfo_height())
      for idx, marker in enumerate(current_pano.markers):
        mx = ((marker.yaw - self.yaw_angle) % 360.0) / 360.0 * iw
        my = 40 + int(
            max(0.0, min(1.0, marker.pitch)) * max(40, ch - 120)
        )
        if (
            15 <= mx <= cw - 25
            and abs(x - mx) <= 16
            and abs(y - my) <= 16
        ):
          return idx, marker
      return None

    def show_marker_info(index: int, marker: Marker) -> None:
      self.selected_marker_idx = index
      draw_editor()
      messagebox.showinfo(
          f"Метка {index + 1}",
          marker.text,
          parent=self.root,
      )

    def delete_marker(index: int, marker: Marker) -> None:
      if not messagebox.askyesno(
          "Удаление метки",
          f"Удалить метку {index + 1}?\n\n{marker.text}",
          parent=self.root,
      ):
        return
      self.cmd_history.execute_command(
          RemoveMarkerCommand(current_pano, marker)
      )
      self._persist_if_editing()
      self.selected_marker_idx = max(0, index - 1)
      self.render()

    drag = {"x": 0}
    pointer = {"x": 0, "y": 0, "moved": False}

    def on_mouse_down(event):
      drag["x"] = event.x
      pointer.update(x=event.x, y=event.y, moved=False)

    def on_mouse_drag(event):
      if abs(event.x - pointer["x"]) + abs(event.y - pointer["y"]) > 4:
        pointer["moved"] = True
      self.yaw_angle = (self.yaw_angle - (event.x - drag["x"]) * 0.4) % 360
      drag["x"] = event.x
      draw_editor()

    def on_mouse_up(event):
      if pointer["moved"] or current_pano is None:
        return
      hit = marker_at(event.x, event.y)
      if hit:
        show_marker_info(*hit)
        return
      if self.marker_mode:
        yaw = self._yaw_from_click(self.yaw_angle, event.x, iw)
        pitch = self._pitch_from_click(event.y, editor_canvas.winfo_height())
        add_marker_at(yaw, pitch)
        self.render()

    def on_right_click(event):
      hit = marker_at(event.x, event.y)
      if hit:
        delete_marker(*hit)

    editor_canvas.bind("<ButtonPress-1>", on_mouse_down)
    editor_canvas.bind("<B1-Motion>", on_mouse_drag)
    editor_canvas.bind("<ButtonRelease-1>", on_mouse_up)
    editor_canvas.bind("<Button-3>", on_right_click)
    editor_canvas.bind("<Configure>", lambda e: draw_editor())
    editor_canvas.config(cursor="crosshair" if self.marker_mode else "fleur")
    self.root.after(30, draw_editor)

    def toggle_marker_mode():
      if current_pano is None:
        messagebox.showwarning(
            "Студия автора",
            "Сначала загрузите хотя бы одну панораму.",
            parent=self.root,
        )
        return
      self.marker_mode = not self.marker_mode
      self.render()

    def add_audio():
      if current_pano is None:
        messagebox.showwarning(
            "Студия автора",
            "Сначала загрузите хотя бы одну панораму.",
            parent=self.root,
        )
        return
      audio_path = filedialog.askopenfilename(
          title="Выберите аудиодорожку",
          filetypes=[("Аудио", "*.mp3 *.wav *.ogg"), ("Все файлы", "*.*")],
          parent=self.root,
      )
      self.cmd_history.execute_command(AttachAudioCommand(current_pano))
      self._persist_if_editing()
      name = Path(audio_path).name if audio_path else "аудиодорожка"
      messagebox.showinfo("Инспектор", f"Прикреплён файл: {name}", parent=self.root)
      self.render()

    def setup_transition():
      if len(self.draft_panoramas) < 2:
        messagebox.showwarning(
            "Переход", "Загрузите минимум 2 панорамы.", parent=self.root
        )
        return
      next_idx = (self.selected_pano_idx + 1) % len(self.draft_panoramas)
      target = self.draft_panoramas[next_idx].title
      messagebox.showinfo(
          "Переход",
          f"Стрелка перехода свяжет «{current_pano.title}» ➔ «{target}».",
          parent=self.root,
      )

    def undo_action():
      if self.cmd_history.undo_last():
        self._persist_if_editing()
        self.selected_pano_idx = min(
            self.selected_pano_idx, max(0, len(self.draft_panoramas) - 1)
        )
        if self.draft_panoramas:
          markers = self.draft_panoramas[self.selected_pano_idx].markers
          self.selected_marker_idx = min(
              self.selected_marker_idx, max(0, len(markers) - 1)
          )
        else:
          self.selected_marker_idx = 0
        self.render()
      else:
        messagebox.showinfo("Отмена", "Нет действий для отмены.", parent=self.root)

    tk.Button(
        right,
        text=(
            "Отменить постановку"
            if self.marker_mode
            else "Поставить метку кликом"
        ),
        width=22,
        bg="#fff2cc" if self.marker_mode else "#f0f0f0",
        state=tk.NORMAL if current_pano else tk.DISABLED,
        command=toggle_marker_mode,
    ).pack(pady=2)
    tk.Button(
        right,
        text="Добавить аудио",
        width=22,
        state=tk.NORMAL if current_pano else tk.DISABLED,
        command=add_audio,
    ).pack(pady=2)
    tk.Button(
        right,
        text="Настроить переход",
        width=22,
        state=tk.NORMAL if len(self.draft_panoramas) >= 2 else tk.DISABLED,
        command=setup_transition,
    ).pack(pady=2)
    tk.Button(
        right, text="↶ Отменить действие", width=22, bg="#fff2cc", command=undo_action
    ).pack(pady=2)

    tk.Label(right, text="Название тура:").pack(anchor="w", pady=(6, 0))
    name_entry = tk.Entry(right, width=25)
    name_entry.insert(
        0, self.editing_tour.title if self.editing_tour else "Новый авторский тур"
    )
    name_entry.pack()

    tk.Label(right, text="Описание:").pack(anchor="w", pady=(4, 0))
    desc_entry = tk.Entry(right, width=25)
    desc_entry.insert(
        0,
        (
            self.editing_tour.description
            if self.editing_tour
            else "Исторический маршрут по центру города"
        ),
    )
    desc_entry.pack()

    tk.Label(right, text="Категория / Стоимость:").pack(anchor="w", pady=(4, 0))
    row_meta = tk.Frame(right)
    row_meta.pack(fill=tk.X)
    categories = ["Замки", "Музеи", "Парки", "Памятники"]
    cat_box = ttk.Combobox(
        row_meta,
        values=categories,
        state="readonly",
        width=11,
    )
    if self.editing_tour and self.editing_tour.category in categories:
      cat_box.set(self.editing_tour.category)
    else:
      cat_box.current(1)
    cat_box.pack(side=tk.LEFT)

    price_entry = tk.Entry(row_meta, width=10)
    price_entry.insert(
        0, self.editing_tour.price if self.editing_tour else "10 BYN"
    )
    price_entry.pack(side=tk.RIGHT)

    self._name_entry = name_entry
    self._desc_entry = desc_entry
    self._category_box = cat_box
    self._price_entry = price_entry

    def send_to_moderation():
      if not self.draft_panoramas:
        messagebox.showwarning(
            "Студия автора",
            "Загрузите хотя бы одну панораму.",
            parent=self.root,
        )
        return
      title = name_entry.get().strip()
      description = desc_entry.get().strip()
      if not title or not description:
        messagebox.showwarning(
            "Студия автора",
            "Заполните название и описание тура.",
            parent=self.root,
        )
        return

      if self.editing_tour:
        tour = self.editing_tour
        tour.title = title
        tour.description = description
        tour.category = cat_box.get()
        tour.price = price_entry.get().strip() or "Бесплатно"
        tour.panoramas = list(self.draft_panoramas)
        self.app.tour_ctrl.update_tour(tour)
        msg = "Изменения сохранены. Тур снова отправлен на модерацию!"
      else:
        current = self.app.auth_ctrl.current_user
        guide = current if isinstance(current, Guide) else Guide(current.id)
        self.app.tour_ctrl.create_tour(
            title,
            description,
            guide,
            category=cat_box.get(),
            country="Беларусь",
            city="Минск",
            price=price_entry.get().strip() or "Бесплатно",
            panoramas=list(self.draft_panoramas),
        )
        msg = "Тур отправлен на модерацию!"

      messagebox.showinfo("Студия автора", msg, parent=self.root)
      self.start_new_tour()

    tk.Button(
        right,
        text="Отправить на модерацию",
        bg="#d5e8d4",
        pady=5,
        command=send_to_moderation,
    ).pack(fill=tk.X, pady=(8, 0))

  def _persist_if_editing(self) -> None:
    if self.editing_tour is None:
      return
    title = self._name_entry.get().strip()
    description = self._desc_entry.get().strip()
    if title:
      self.editing_tour.title = title
    if description:
      self.editing_tour.description = description
    self.editing_tour.category = self._category_box.get()
    self.editing_tour.price = self._price_entry.get().strip() or "Бесплатно"
    self.editing_tour.panoramas = list(self.draft_panoramas)
    self.app.tour_ctrl.persist_edits(self.editing_tour)

  def edit_tour(self, tour: Tour) -> None:
    """Загружает возвращённый тур в студию для доработки."""
    self.editing_tour = tour
    self.draft_panoramas = list(tour.panoramas)
    self.selected_pano_idx = 0
    self.selected_marker_idx = 0
    self.yaw_angle = 0.0
    self.marker_mode = False
    self.cmd_history = CommandHistory()
    self.render()

  def start_new_tour(self) -> None:
    """Сбрасывает студию к созданию нового тура."""
    self.editing_tour = None
    self.draft_panoramas = []
    self.selected_pano_idx = 0
    self.selected_marker_idx = 0
    self.yaw_angle = 0.0
    self.marker_mode = False
    self.cmd_history = CommandHistory()
    self.render()

  @staticmethod
  def _yaw_from_click(view_yaw: float, x: int, image_width: int) -> float:
    """Переводит x-координату клика в угол панорамы."""
    width = max(1, image_width)
    offset = int((view_yaw / 360.0) * width) % width
    return ((offset + x) % width) / width * 360.0

  @staticmethod
  def _pitch_from_click(y: int, canvas_height: int) -> float:
    """Переводит y-координату клика в вертикальное положение метки (0..1)."""
    span = max(40, canvas_height - 120)
    return max(0.0, min(1.0, (y - 40) / span))

  def _select_pano(self, index: int) -> None:
    self.selected_pano_idx = index
    self.selected_marker_idx = 0
    self.yaw_angle = 0.0
    self.marker_mode = False
    self.render()
class ModeratorView(ViewInterface):
  """Окно 5: Панель модератора с реальным предпросмотром 360° (стр. 4 и 20)."""

  def __init__(self, root: tk.Tk, app: "Application"):
    self.root = root
    self.app = app
    self.selected_tour: Tour | None = None
    self.preview_pano_idx: int = 0
    self.yaw_angle: float = 0.0
    self._preview_img_ref = None

  def render(self) -> None:
    self.app.clear_screen()
    top = tk.Frame(self.root, bg="#e1d5e7", pady=10, padx=15)
    top.pack(fill=tk.X)
    tk.Label(
        top, text="Панель модератора", bg="#e1d5e7", font=("Arial", 12, "bold")
    ).pack(side=tk.LEFT)
    tk.Button(top, text="Выход", command=self.app.show_login).pack(side=tk.RIGHT)
    tk.Label(
        top, text=f"Модератор: {self.app.auth_ctrl.current_user.id}", bg="#e1d5e7"
    ).pack(side=tk.RIGHT, padx=15)

    body = tk.Frame(self.root, padx=15, pady=12)
    body.pack(fill=tk.BOTH, expand=True)

    queue = [t for t in self.app.tour_ctrl.tours if t.status == "ON_MODERATION"]
    left = tk.LabelFrame(
        body, text=f"Очередь на проверку ({len(queue)})", padx=6, pady=6, width=230
    )
    left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 15))
    left.pack_propagate(False)

    right = tk.LabelFrame(body, text="Предпросмотр тура", padx=15, pady=10)
    right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    canvas_q = tk.Canvas(left, highlightthickness=0)
    sb = tk.Scrollbar(left, orient="vertical", command=canvas_q.yview)
    scroll_frame = tk.Frame(canvas_q)
    scroll_frame.bind(
        "<Configure>", lambda e: canvas_q.configure(scrollregion=canvas_q.bbox("all"))
    )
    canvas_q.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas_q.configure(yscrollcommand=sb.set)
    canvas_q.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    sb.pack(side=tk.RIGHT, fill=tk.Y)

    if not queue:
      tk.Label(
          scroll_frame, text="Очередь пуста.\nВсе туры проверены!", fg="#666666"
      ).pack(pady=40, padx=20)
    preview_title = tk.Label(
        right,
        text="Нет туров для предпросмотра" if not queue else "Выберите тур слева",
        font=("Arial", 11, "bold"),
    )
    preview_title.pack(anchor="w")

    preview_info = tk.Label(right, text="", fg="#444444", font=("Arial", 9))
    preview_info.pack(anchor="w")

    pano_canvas = tk.Canvas(
        right, bg="#222222", height=160, highlightthickness=0, cursor="fleur"
    )
    pano_canvas.pack(fill=tk.X, pady=6)

    def show_marker_info(index: int) -> None:
      if not self.selected_tour or not self.selected_tour.panoramas:
        return
      pano = self.selected_tour.panoramas[self.preview_pano_idx]
      if 0 <= index < len(pano.markers):
        marker = pano.markers[index]
        messagebox.showinfo(
            f"Метка {index + 1} — {pano.title}",
            marker.text,
            parent=self.root,
        )

    def draw_preview():
      pano_canvas.delete("all")
      cw = max(550, pano_canvas.winfo_width())
      if not self.selected_tour or not self.selected_tour.panoramas:
        pano_canvas.create_text(
            cw // 2, 80, text="[ 360° ПАНОРАМА ]", fill="white", font=("Arial", 13, "bold")
        )
        return
      pano = self.selected_tour.panoramas[self.preview_pano_idx]
      self._preview_img_ref = self.app.view_traveler._load_panorama_image(
          pano.file_url, 160
      )
      if self._preview_img_ref:
        iw = self._preview_img_ref.width()
        ox = int((self.yaw_angle / 360.0) * iw) % iw
        x1 = -ox
        while x1 < cw:
          pano_canvas.create_image(x1, 0, anchor="nw", image=self._preview_img_ref)
          x1 += iw
      else:
        pano_canvas.create_text(
            cw // 2,
            70,
            text=f"[ 360° ПАНОРАМА: {pano.title} ]",
            fill="white",
            font=("Arial", 12, "bold"),
        )
      for idx, marker in enumerate(pano.markers):
        mx = ((marker.yaw - self.yaw_angle) % 360.0) / 360.0 * (
            self._preview_img_ref.width() if self._preview_img_ref else cw
        )
        my = 24 + int(max(0.0, min(1.0, marker.pitch)) * 96)
        if 12 <= mx <= cw - 22:
          tag = f"preview_marker_{idx}"
          pano_canvas.create_oval(
              mx - 10,
              my - 10,
              mx + 10,
              my + 10,
              fill="white",
              outline="#4a69bd",
              width=2,
              tags=tag,
          )
          pano_canvas.create_text(
              mx,
              my,
              text=str(idx + 1),
              fill="#1a1a1a",
              font=("Arial", 8, "bold"),
              tags=tag,
          )
          pano_canvas.tag_bind(
              tag,
              "<Button-1>",
              lambda e, i=idx: show_marker_info(i),
          )
      pano_canvas.create_text(
          10,
          145,
          anchor="w",
          fill="#ffe6cc",
          font=("Arial", 9, "bold"),
          text=(
              f"Локация {self.preview_pano_idx + 1}/{len(self.selected_tour.panoramas)} | "
              f"Меток: {len(pano.markers)} | Клик по номеру — справка"
          ),
      )

    drag = {"x": 0}
    pano_canvas.bind("<ButtonPress-1>", lambda e: drag.update(x=e.x))
    pano_canvas.bind(
        "<B1-Motion>",
        lambda e: (
            setattr(self, "yaw_angle", (self.yaw_angle - (e.x - drag["x"]) * 0.4) % 360),
            drag.update(x=e.x),
            draw_preview(),
        ),
    )

    def next_preview_pano():
      if self.selected_tour and self.selected_tour.panoramas:
        self.preview_pano_idx = (self.preview_pano_idx + 1) % len(
            self.selected_tour.panoramas
        )
        self.yaw_angle = 0.0
        draw_preview()

    tk.Button(right, text="Следующая панорама тура ➔", command=next_preview_pano).pack(
        anchor="e"
    )
    tk.Label(right, text="Критерии проверки:", font=("Arial", 10, "bold")).pack(
        anchor="w"
    )
    criteria_vars: list[tk.BooleanVar] = []
    for c in ["Четкость 360° фото", "Достоверность описаний", "Качество аудиодорожки"]:
      v = tk.BooleanVar(value=False)
      criteria_vars.append(v)
      tk.Checkbutton(
          right, text=c, variable=v, state=tk.NORMAL if queue else tk.DISABLED
      ).pack(anchor="w")

    comment_entry = tk.Entry(right, width=48)
    comment_entry.insert(0, "Замечания (если отклонено)")
    if not queue:
      comment_entry.config(state=tk.DISABLED)
    comment_entry.pack(anchor="w", pady=6)

    def select_tour(tour: Tour):
      self.selected_tour = tour
      self.preview_pano_idx = 0
      self.yaw_angle = 0.0
      for v in criteria_vars:
        v.set(False)
      preview_title.config(text=f"Предпросмотр: {tour.title}")
      preview_info.config(
          text=f"Автор: {tour.author.id} | Категория: {tour.category} | Цена: {tour.price}"
      )
      draw_preview()

    for tour in queue:
      tk.Button(
          scroll_frame,
          text=f"{tour.title}\nАвтор: {tour.author.id}\nОтправлено: {tour.submitted_date}",
          width=24,
          wraplength=190,
          justify="left",
          anchor="w",
          pady=4,
          command=lambda t=tour: select_tour(t),
      ).pack(pady=3, padx=2)

    if queue:
      self.root.after(30, lambda: select_tour(queue[0]))

    btns = tk.Frame(right)
    btns.pack(fill=tk.X, pady=4)

    def decide(approved: bool):
      if not self.selected_tour:
        return
      ok, msg = self.app.mod_ctrl.review_tour(
          self.selected_tour, approved, comment_entry.get(), all(v.get() for v in criteria_vars)
      )
      if not ok:
        messagebox.showwarning("Проверка не завершена", msg, parent=self.root)
        return
      messagebox.showinfo("Модерация", msg, parent=self.root)
      self.selected_tour = None
      self.render()

    st = tk.NORMAL if queue else tk.DISABLED
    tk.Button(
        btns,
        text="Отклонить (на доработку)",
        bg="#f8cecc",
        state=st,
        command=lambda: decide(False),
    ).pack(side=tk.LEFT, padx=5)
    tk.Button(
        btns,
        text="Одобрить и опубликовать",
        bg="#d5e8d4",
        state=st,
        command=lambda: decide(True),
    ).pack(side=tk.RIGHT, padx=5)
