import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageTk
from ai_processor import FaceAnalyzer
from image_utils import extract_canvas_image
from pdf_generator import save_to_pdf
import os

class BadgeEditor(ctk.CTkFrame):
    def __init__(self, master, image_path=None):
        super().__init__(master)
        
        self.canvas_size = 650
        
        # Инициализируем ИИ один раз при запуске программы
        self.analyzer = FaceAnalyzer()
        
        # --- ЛЕВАЯ ЧАСТЬ (Галерея исходников) ---
        self.sources_frame = ctk.CTkFrame(self, width=150)
        self.sources_frame.pack(side="left", fill="y", padx=10, pady=10)
        
        self.sources_label = ctk.CTkLabel(self.sources_frame, text="Исходники", font=("Arial", 16, "bold"))
        self.sources_label.pack(pady=10)
        
        self.sources_scroll = ctk.CTkScrollableFrame(self.sources_frame, width=130)
        self.sources_scroll.pack(fill="both", expand=True, padx=5, pady=5)
        
        # --- ЦЕНТРАЛЬНАЯ ЧАСТЬ (Редактор) ---
        self.left_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        self.right_frame = ctk.CTkFrame(self, width=250)
        self.right_frame.pack(side="right", fill="y", padx=10, pady=10)
        
        # --- ЛЕВАЯ ЧАСТЬ (Редактор) ---
        self.top_bar = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        self.top_bar.pack(fill="x", pady=(0, 10))
        
        self.btn_load = ctk.CTkButton(self.top_bar, text="Загрузить фото", command=self.open_file)
        self.btn_load.pack(side="left")
        
        self.btn_load_folder = ctk.CTkButton(self.top_bar, text="Загрузить папку", command=self.open_folder)
        self.btn_load_folder.pack(side="left", padx=10)
        
        self.status_label = ctk.CTkLabel(self.top_bar, text="Загрузите фото для начала", font=("Arial", 18, "bold"))
        self.status_label.pack(side="left", expand=True)
        
        self.canvas = tk.Canvas(self.left_frame, width=self.canvas_size, height=self.canvas_size, bg="#242424", highlightthickness=0)
        self.canvas.pack(pady=10)
        
        self.controls_frame = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        self.controls_frame.pack(fill="x", pady=5)
        
        self.btn_prev = ctk.CTkButton(self.controls_frame, text="< Предыдущее", command=self.prev_candidate, state="disabled")
        self.btn_prev.pack(side="left")
        
        self.btn_confirm = ctk.CTkButton(self.controls_frame, text="Подтвердить", fg_color="green", hover_color="darkgreen", command=self.confirm_action, state="disabled")
        self.btn_confirm.pack(side="left", expand=True, padx=10)
        
        self.btn_delete = ctk.CTkButton(self.controls_frame, text="Удалить", fg_color="#c23232", hover_color="#8f2121", command=self.delete_action, width=80)
        # Изначально скрываем кнопку удаления (покажем только в режиме редактирования)
        
        self.btn_next = ctk.CTkButton(self.controls_frame, text="Следующее >", command=self.next_candidate, state="disabled")
        self.btn_next.pack(side="right")
        
        self.controls_frame2 = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        self.controls_frame2.pack(fill="x", pady=(0, 5))
        self.btn_manual = ctk.CTkButton(self.controls_frame2, text="+ Добавить вручную (если лицо не найдено)", fg_color="#333333", hover_color="#4d4d4d", command=self.add_manual_candidate, state="disabled")
        self.btn_manual.pack(fill="x")
        
        # --- ПРАВАЯ ЧАСТЬ (Очередь печати / Макет PDF) ---
        self.queue_label = ctk.CTkLabel(self.right_frame, text="Лист PDF (0 шт.)", font=("Arial", 16, "bold"))
        self.queue_label.pack(pady=10)
        
        self.queue_scroll = ctk.CTkScrollableFrame(self.right_frame, width=180)
        self.queue_scroll.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.btn_pdf = ctk.CTkButton(self.right_frame, text="Сгенерировать PDF", fg_color="orange", hover_color="darkorange", text_color="black", command=self.generate_pdf, state="disabled")
        self.btn_pdf.pack(pady=10, padx=10, fill="x")

        # Переменные состояния
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.drag_data = {"x": 0, "y": 0}
        
        self.candidates = []
        self.current_idx = 0
        self.print_queue = [] # Хранит словари с состояниями каждой картинки
        self.source_images = [] # Список dict: {"path": str, "candidates": list, "current_idx": int, "original": Image, "btn": widget}
        self.active_source_idx = -1
        
        self.edit_mode = False
        self.edit_queue_idx = -1
        
        self.image_path = None
        self.original_image = None
        
        # Привязки Canvas
        self.canvas.bind("<ButtonPress-1>", self.on_drag_start)
        self.canvas.bind("<B1-Motion>", self.on_drag_motion)
        self.canvas.bind("<MouseWheel>", self.on_zoom) 
        
        self.image_id = self.canvas.create_image(0, 0, anchor=tk.NW, image=None)
        self.mask_tk = self.create_mask()
        self.mask_id = self.canvas.create_image(self.canvas_size/2, self.canvas_size/2, anchor=tk.CENTER, image=self.mask_tk, state="disabled")
        
        if image_path:
            self.load_image_and_run(image_path)
            
    def open_file(self):
        paths = filedialog.askopenfilenames(filetypes=[("Images", "*.jpg *.png *.jpeg")])
        if paths:
            self.add_to_sources(paths)
                
    def open_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            valid_exts = {".jpg", ".jpeg", ".png"}
            paths = []
            for f in os.listdir(folder):
                if os.path.splitext(f)[1].lower() in valid_exts:
                    paths.append(os.path.join(folder, f))
            if paths:
                self.add_to_sources(paths)
                
    def add_to_sources(self, paths):
        added = 0
        for p in paths:
            if any(item["path"] == p for item in self.source_images):
                continue
            
            idx = len(self.source_images)
            try:
                img = Image.open(p)
                img.thumbnail((100, 100))
                thumb_tk = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            except Exception as e:
                print(f"Ошибка чтения {p}: {e}")
                continue
                
            btn = ctk.CTkButton(
                self.sources_scroll, 
                image=thumb_tk, 
                text="", 
                width=110, 
                height=110,
                fg_color="transparent",
                command=lambda i=idx: self.switch_source(i)
            )
            btn.image = thumb_tk
            btn.pack(pady=5)
            
            self.source_images.append({
                "path": p,
                "candidates": None,
                "current_idx": 0,
                "btn": btn
            })
            added += 1
            
        if added > 0:
            self.status_label.configure(text=f"Добавлено фото: {added} шт.", text_color="yellow")
            if self.active_source_idx == -1:
                self.switch_source(0)
            self.update_buttons()

    def switch_source(self, idx):
        if self.active_source_idx != -1 and self.active_source_idx < len(self.source_images):
            self.source_images[self.active_source_idx]["current_idx"] = self.current_idx
            self.source_images[self.active_source_idx]["btn"].configure(fg_color="transparent")
            
        self.active_source_idx = idx
        item = self.source_images[idx]
        item["btn"].configure(fg_color="#4a4a4a")
        
        self.image_path = item["path"]
        
        try:
            orig = Image.open(self.image_path)
            if orig.mode != "RGB":
                orig = orig.convert("RGB")
            self.original_image = orig
        except Exception as e:
            print(f"Ошибка загрузки: {e}")
            return
            
        if item.get("candidates") is None:
            self.status_label.configure(text="Идет анализ ИИ...", text_color="white")
            self.update()
            _, item["candidates"] = self.analyzer.analyze_image(self.image_path)
            if not item["candidates"]:
                item["candidates"] = [{"desc": "Вся картинка", "scale_factor": 1.0, "offset": (0, 0)}]
            for c in item["candidates"]:
                c["queue_idx"] = None
                
        self.candidates = item["candidates"]
        self.current_idx = item["current_idx"]
        self.edit_mode = False
        self.load_candidate()

    def load_candidate(self):
        c = self.candidates[self.current_idx]
        
        desc = c["desc"]
        if "Single" in desc: ru_desc = "Одиночное лицо"
        elif "Pair" in desc: ru_desc = "Парное фото"
        elif "Group" in desc: ru_desc = "Общая группа"
        else: ru_desc = desc
            
        self.status_label.configure(text=f"{ru_desc} ({self.current_idx + 1} из {len(self.candidates)})", text_color="white")
        
        self.scale = c["scale_factor"]
        self.offset_x = c["offset"][0]
        self.offset_y = c["offset"][1]
        
        # Если мы уже подтверждали эту картинку и находимся на ней
        if c.get("queue_idx") is not None:
            self.btn_confirm.configure(text="Уже в очереди", fg_color="gray", state="disabled")
        else:
            self.btn_confirm.configure(text="Подтвердить", fg_color="green", state="normal")
            
        self.edit_mode = False
        
        # Скрываем кнопку удаления, возвращаем подтверждение на все доступное место
        self.btn_delete.pack_forget()
        self.btn_confirm.pack(side="left", expand=True, padx=10)
        
        self.update_image()
        self.update_buttons()

    def load_from_queue_for_edit(self, queue_idx):
        item = self.print_queue[queue_idx]
        
        self.image_path = item["path"]
        try:
            orig = Image.open(self.image_path)
            if orig.mode != "RGB":
                orig = orig.convert("RGB")
            self.original_image = orig
        except Exception as e:
            print(f"Ошибка загрузки: {e}")
            return
            
        self.scale = item["scale"]
        self.offset_x = item["offset_x"]
        self.offset_y = item["offset_y"]
        
        self.status_label.configure(text=f"Редактирование значка #{queue_idx + 1}", text_color="orange")
        self.btn_confirm.configure(text="Сохранить изменения", fg_color="#0052cc", state="normal")
        
        self.edit_mode = True
        self.edit_queue_idx = queue_idx
        
        self.btn_prev.configure(state="disabled")
        self.btn_next.configure(state="disabled")
        
        # Показываем кнопку удаления
        self.btn_confirm.pack(side="left", expand=True, padx=(10, 5))
        self.btn_delete.pack(side="left", padx=(0, 10))
        
        self.update_image()

    def delete_action(self):
        if not self.edit_mode: return
        
        idx = self.edit_queue_idx
        # Удаляем виджет из интерфейса
        self.print_queue[idx]["widget"].destroy()
        # Удаляем из очереди
        self.print_queue.pop(idx)
        
        # Обновляем индексы в ИИ-кандидатах, чтобы мы снова могли их подтвердить, 
        # а также чтобы не сломались ссылки у оставшихся элементов
        for c in self.candidates:
            if c.get("queue_idx") == idx:
                c["queue_idx"] = None
            elif c.get("queue_idx") is not None and c["queue_idx"] > idx:
                c["queue_idx"] -= 1
                
        # Обновляем лямбда-функции у оставшихся миниатюр
        for i, item in enumerate(self.print_queue):
            item["widget"].configure(command=lambda current_i=i: self.load_from_queue_for_edit(current_i))
            
        self.edit_mode = False
        self.update_queue_ui()
        self.load_candidate() # Возвращаемся к текущему ИИ-кандидату

    def confirm_action(self):
        # Генерируем финальный круг 650x650
        bg_strategy = "mirror"
        if self.edit_mode:
            item = self.print_queue[self.edit_queue_idx]
            bg_strategy = item.get("bg_strategy", "mirror")
            
        final_img = extract_canvas_image(
            self.original_image, 
            self.scale, 
            self.offset_x, 
            self.offset_y, 
            self.canvas_size,
            bg_strategy
        )
        
        # Делаем миниатюру для панели справа
        thumb = final_img.resize((150, 150), Image.Resampling.LANCZOS)
        
        # Рисуем красную обводку (безопасная зона 4.4 см) на самой миниатюре
        thumb_draw = ImageDraw.Draw(thumb)
        thumb_draw.ellipse([15, 15, 135, 135], outline="red", width=2)
        
        thumb_tk = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(150, 150))
        
        if self.edit_mode:
            # Заменяем старую картинку
            item = self.print_queue[self.edit_queue_idx]
            item["scale"] = self.scale
            item["offset_x"] = self.offset_x
            item["offset_y"] = self.offset_y
            item["final_img"] = final_img
            
            # Обновляем кнопку-миниатюру
            item["widget"].configure(image=thumb_tk)
            item["widget"].image = thumb_tk 
            
            # Возвращаемся в обычный режим
            self.edit_mode = False
            self.load_candidate()
            
        else:
            c = self.candidates[self.current_idx]
            
            # Добавляем новую картинку в список
            idx = len(self.print_queue)
            c["queue_idx"] = idx # Отмечаем, что этот ИИ-вариант уже в очереди
            
            # Кликабельная миниатюра
            btn = ctk.CTkButton(
                self.queue_scroll, 
                image=thumb_tk, 
                text="", 
                width=160, 
                height=160,
                fg_color="transparent",
                command=lambda i=idx: self.load_from_queue_for_edit(i)
            )
            btn.image = thumb_tk
            # Привязка правого клика (контекстное меню заливки)
            btn.bind("<Button-3>", lambda e, i=idx: self.show_bg_menu(e, i))
            btn.pack(pady=5)
            
            item = {
                "path": self.image_path,
                "scale": self.scale,
                "offset_x": self.offset_x,
                "offset_y": self.offset_y,
                "bg_strategy": "mirror",
                "final_img": final_img,
                "widget": btn
            }
            self.print_queue.append(item)
            
            # Листаем дальше
            self.next_candidate()
                
        self.update_queue_ui()
        
    def update_queue_ui(self):
        count = len(self.print_queue)
        self.queue_label.configure(text=f"Лист PDF ({count} шт.)")
        self.btn_pdf.configure(state="normal" if count > 0 else "disabled")
        if count > 0:
            self.btn_pdf.configure(text=f"Сгенерировать PDF ({count})")

    def show_bg_menu(self, event, idx):
        menu = ctk.CTkToplevel(self)
        menu.overrideredirect(True)
        menu.geometry(f"+{event.x_root}+{event.y_root}")
        menu.attributes("-topmost", True)
        
        menu.focus_set()
        menu.bind("<FocusOut>", lambda e: menu.destroy())
        
        frame = ctk.CTkFrame(menu, fg_color="#2b2b2b", border_width=1, border_color="#555555", corner_radius=5)
        frame.pack(fill="both", expand=True)
        
        options = [
            ("Заливка: Зеркало", "mirror"),
            ("Заливка: Растягивание", "replicate"),
            ("Заливка: Один цвет", "solid"),
            ("Заливка: Старое размытие", "blur")
        ]
        
        for text, strat in options:
            btn = ctk.CTkButton(
                frame, text=text, fg_color="transparent", anchor="w", corner_radius=3,
                hover_color="#3a3a3a", text_color="white",
                command=lambda s=strat: [self.change_bg_strategy(idx, s), menu.destroy()]
            )
            btn.pack(fill="x", padx=4, pady=2)
            
        sep = ctk.CTkFrame(frame, height=1, fg_color="#555555")
        sep.pack(fill="x", padx=4, pady=2)
        
        btn_export = ctk.CTkButton(
            frame, text="Экспорт в PNG...", fg_color="transparent", anchor="w", corner_radius=3,
            hover_color="#3a3a3a", text_color="#64B5F6",
            command=lambda: [self.export_png(idx), menu.destroy()]
        )
        btn_export.pack(fill="x", padx=4, pady=2)
        
        btn_import = ctk.CTkButton(
            frame, text="Заменить на свою...", fg_color="transparent", anchor="w", corner_radius=3,
            hover_color="#3a3a3a", text_color="#81C784",
            command=lambda: [self.replace_from_png(idx), menu.destroy()]
        )
        btn_import.pack(fill="x", padx=4, pady=2)
        
    def export_png(self, idx):
        item = self.print_queue[idx]
        path = filedialog.asksaveasfilename(
            defaultextension=".png", 
            filetypes=[("PNG Image", "*.png")],
            title="Сохранить значок как PNG"
        )
        if path:
            item["final_img"].save(path)
            import os
            filename = os.path.basename(path)
            self.status_label.configure(text=f"Сохранено в {filename}", text_color="green")
            
    def replace_from_png(self, idx):
        item = self.print_queue[idx]
        path = filedialog.askopenfilename(
            filetypes=[("Image files", "*.png *.jpg *.jpeg")],
            title="Выберите картинку для замены"
        )
        if path:
            try:
                new_img = Image.open(path)
                if new_img.mode != "RGB":
                    new_img = new_img.convert("RGB")
                    
                new_img = new_img.resize((self.canvas_size, self.canvas_size), Image.Resampling.LANCZOS)
                
                circle_mask = Image.new("L", (self.canvas_size, self.canvas_size), 0)
                ImageDraw.Draw(circle_mask).ellipse([0, 0, self.canvas_size, self.canvas_size], fill=255)
                white_bg = Image.new("RGB", (self.canvas_size, self.canvas_size), (255, 255, 255))
                white_bg.paste(new_img, (0, 0), circle_mask)
                
                item["final_img"] = white_bg
                item["bg_strategy"] = "custom"
                item["path"] = path
                
                thumb = white_bg.resize((150, 150), Image.Resampling.LANCZOS)
                thumb_draw = ImageDraw.Draw(thumb)
                thumb_draw.ellipse([15, 15, 135, 135], outline="red", width=2)
                thumb_tk = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(150, 150))
                
                item["widget"].configure(image=thumb_tk)
                item["widget"].image = thumb_tk
                
                self.status_label.configure(text="Значок успешно заменен!", text_color="green")
            except Exception as e:
                self.status_label.configure(text=f"Ошибка загрузки: {e}", text_color="red")
            
    def change_bg_strategy(self, idx, strategy):
        # Если индекс изменился из-за удалений, нужно найти правильный item
        # Но мы не удаляем из очереди, только заменяем
        item = self.print_queue[idx]
        if item.get("bg_strategy") == strategy: return
        item["bg_strategy"] = strategy
        
        try:
            orig = Image.open(item["path"])
            if orig.mode != "RGB":
                orig = orig.convert("RGB")
        except:
            return
        
        # Перегенерируем картинку
        final_img = extract_canvas_image(
            orig, 
            item["scale"], 
            item["offset_x"], 
            item["offset_y"], 
            self.canvas_size,
            strategy
        )
        item["final_img"] = final_img
        
        # Обновляем миниатюру
        thumb = final_img.resize((150, 150), Image.Resampling.LANCZOS)
        thumb_draw = ImageDraw.Draw(thumb)
        thumb_draw.ellipse([15, 15, 135, 135], outline="red", width=2)
        thumb_tk = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(150, 150))
        
        item["widget"].configure(image=thumb_tk)
        item["widget"].image = thumb_tk
        
        # Если мы прямо сейчас редактируем эту картинку
        if self.edit_mode and self.edit_queue_idx == idx:
            # Не обновляем главный холст, так как эффекты фона там не показываются
            pass

    def generate_pdf(self):
        if not self.print_queue: return
        images = [item["final_img"] for item in self.print_queue]
        
        output_file = filedialog.asksaveasfilename(
            defaultextension=".pdf", 
            filetypes=[("PDF Document", "*.pdf")],
            title="Сохранить лист для печати",
            initialfile="badges_print.pdf"
        )
        
        if output_file:
            success = save_to_pdf(images, output_file)
            if success:
                import os
                filename = os.path.basename(output_file)
                self.status_label.configure(text=f"УРА! PDF сохранен: {filename}", text_color="green")
    def update_buttons(self):
        if not self.edit_mode:
            self.btn_prev.configure(state="normal" if self.current_idx > 0 else "disabled")
            if self.current_idx < len(self.candidates) - 1:
                self.btn_next.configure(state="normal", text="Следующее >")
            elif self.active_source_idx != -1 and self.active_source_idx < len(self.source_images) - 1:
                self.btn_next.configure(state="normal", text="След. фото >")
            else:
                self.btn_next.configure(state="disabled", text="Следующее >")
            self.btn_manual.configure(state="normal" if self.image_path else "disabled")
        else:
            self.btn_manual.configure(state="disabled")

    def prev_candidate(self):
        if self.current_idx > 0:
            self.current_idx -= 1
            self.load_candidate()
            
    def next_candidate(self):
        c_curr = self.candidates[self.current_idx]
        if "return_idx" in c_curr and c_curr["return_idx"] is not None:
            ret = c_curr["return_idx"]
            c_curr["return_idx"] = None
            self.current_idx = ret
            self.load_candidate()
            return
            
        if self.current_idx < len(self.candidates) - 1:
            self.current_idx += 1
            self.load_candidate()
        else:
            if self.active_source_idx != -1 and self.active_source_idx < len(self.source_images) - 1:
                self.switch_source(self.active_source_idx + 1)
            else:
                self.status_label.configure(text="Вы проверили все варианты на этом фото!", text_color="white")
                self.btn_confirm.configure(text="Уже в очереди", fg_color="gray", state="disabled")
                self.update_buttons()

    def add_manual_candidate(self):
        if not self.original_image: return
        w, h = self.original_image.size
        # Подбираем начальный масштаб так, чтобы умещалось по меньшей стороне
        sf = self.canvas_size / min(w, h)
        off_x = (self.canvas_size - w * sf) / 2
        off_y = (self.canvas_size - h * sf) / 2
        
        c = {
            "type": "manual",
            "desc": "Ручной выбор",
            "scale_factor": sf,
            "offset": (off_x, off_y),
            "queue_idx": None,
            "return_idx": self.current_idx
        }
        
        # Помещаем в конец очереди
        self.candidates.append(c)
        self.current_idx = len(self.candidates) - 1
        
        self.load_candidate()

    def create_mask(self):
        size = self.canvas_size
        outer_radius = size / 2
        inner_radius = 260 
        
        mask = Image.new("RGBA", (size, size), (15, 15, 15, 255))
        alpha = Image.new("L", (size, size), 255)
        alpha_draw = ImageDraw.Draw(alpha)
        
        bbox_outer = [size/2 - outer_radius, size/2 - outer_radius, size/2 + outer_radius, size/2 + outer_radius]
        alpha_draw.ellipse(bbox_outer, fill=210)
        
        bbox_inner = [size/2 - inner_radius, size/2 - inner_radius, size/2 + inner_radius, size/2 + inner_radius]
        alpha_draw.ellipse(bbox_inner, fill=0)
        
        mask.putalpha(alpha)
        return ImageTk.PhotoImage(mask)

    def update_image(self):
        if not self.original_image: return
        w, h = self.original_image.size
        
        # Полный размер, если бы мы масштабировали целиком
        new_w = w * self.scale
        new_h = h * self.scale
        
        # Определяем видимую область на отмасштабированном изображении (в пикселях)
        left_s = -self.offset_x
        top_s = -self.offset_y
        right_s = self.canvas_size - self.offset_x
        bottom_s = self.canvas_size - self.offset_y
        
        # Пересекаем с реальными границами изображения
        left_s = max(0, min(new_w, left_s))
        top_s = max(0, min(new_h, top_s))
        right_s = max(0, min(new_w, right_s))
        bottom_s = max(0, min(new_h, bottom_s))
        
        # Если картинка полностью вне экрана
        if right_s <= left_s or bottom_s <= top_s:
            self.canvas.itemconfig(self.image_id, image="")
            return
            
        # Работаем всегда с оригиналом, чтобы не терять качество при зуме
        source_img = self.original_image
        
        # Переводим координаты обрезки на исходное изображение
        left_orig = left_s / self.scale
        top_orig = top_s / self.scale
        right_orig = right_s / self.scale
        bottom_orig = bottom_s / self.scale
        
        left_orig_int = int(left_orig)
        top_orig_int = int(top_orig)
        right_orig_int = max(left_orig_int + 1, int(right_orig))
        bottom_orig_int = max(top_orig_int + 1, int(bottom_orig))
        
        crop_box = (left_orig_int, top_orig_int, right_orig_int, bottom_orig_int)
        
        # Вырезаем нужный кусок
        cropped = source_img.crop(crop_box)
        
        # Масштабируем этот кусок до нужного экранного размера
        target_w = int((right_orig_int - left_orig_int) * self.scale)
        target_h = int((bottom_orig_int - top_orig_int) * self.scale)
        
        if target_w > 0 and target_h > 0:
            resized = cropped.resize((target_w, target_h), Image.BILINEAR)
            self.tk_image = ImageTk.PhotoImage(resized)
            
            # Компенсация округления для устранения "тряски"
            shift_x = (left_orig - left_orig_int) * self.scale
            shift_y = (top_orig - top_orig_int) * self.scale
            
            canvas_x = self.offset_x + left_s - shift_x
            canvas_y = self.offset_y + top_s - shift_y
            
            self.canvas.itemconfig(self.image_id, image=self.tk_image)
            self.canvas.coords(self.image_id, canvas_x, canvas_y)
            self.canvas.tag_raise(self.mask_id)

    def on_drag_start(self, event):
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y

    def on_drag_motion(self, event):
        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]
        self.offset_x += dx
        self.offset_y += dy
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self.update_image()

    def on_zoom(self, event):
        if event.delta > 0:
            scale_modifier = 1.05 
        else:
            scale_modifier = 0.95 
            
        cx = self.canvas_size / 2
        cy = self.canvas_size / 2
        
        dx = cx - self.offset_x
        dy = cy - self.offset_y
        
        self.offset_x = cx - dx * scale_modifier
        self.offset_y = cy - dy * scale_modifier
        
        self.scale *= scale_modifier
        self.update_image()

if __name__ == "__main__":
    import sys
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    
    app = ctk.CTk()
    app.title("Редактор значков")
    app.geometry("1200x850") 
    
    img_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    editor = BadgeEditor(app, img_path)
    editor.pack(fill="both", expand=True)
    
    app.mainloop()
