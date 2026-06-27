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
        
        # Основной макет: Левая часть (редактор) и Правая часть (боковая панель PDF)
        self.left_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        self.right_frame = ctk.CTkFrame(self, width=250)
        self.right_frame.pack(side="right", fill="y", padx=10, pady=10)
        
        # --- ЛЕВАЯ ЧАСТЬ (Редактор) ---
        self.top_bar = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        self.top_bar.pack(fill="x", pady=(0, 10))
        
        self.btn_load = ctk.CTkButton(self.top_bar, text="Загрузить фото", command=self.open_file)
        self.btn_load.pack(side="left")
        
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
        path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.png *.jpeg")])
        if path:
            self.load_image_and_run(path)
            
    def load_image_and_run(self, path):
        self.image_path = path
        try:
            self.original_image = Image.open(path)
            if self.original_image.mode != "RGB":
                self.original_image = self.original_image.convert("RGB")
        except Exception as e:
            print(f"Ошибка загрузки: {e}")
            return
            
        self.status_label.configure(text="Идет анализ ИИ...", text_color="white")
        self.update() # Принудительное обновление интерфейса
        self.run_ai()

    def run_ai(self):
        analyzer = FaceAnalyzer()
        _, self.candidates = analyzer.analyze_image(self.image_path)
        if not self.candidates:
            self.candidates = [{"desc": "Вся картинка", "scale_factor": 1.0, "offset": (0, 0)}]
            
        # Добавляем поле для отслеживания, подтвержден ли уже этот кандидат
        for c in self.candidates:
            c["queue_idx"] = None
            
        self.current_idx = 0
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
        
        self.original_image = item["original"]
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
        final_img = extract_canvas_image(
            self.original_image, 
            self.scale, 
            self.offset_x, 
            self.offset_y, 
            self.canvas_size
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
            btn.pack(pady=5)
            
            item = {
                "original": self.original_image,
                "scale": self.scale,
                "offset_x": self.offset_x,
                "offset_y": self.offset_y,
                "final_img": final_img,
                "widget": btn
            }
            self.print_queue.append(item)
            
            # Листаем дальше
            if self.current_idx < len(self.candidates) - 1:
                self.next_candidate()
            else:
                self.status_label.configure(text="Вы проверили все варианты на этом фото!", text_color="white")
                self.btn_confirm.configure(text="Уже в очереди", fg_color="gray", state="disabled")
                
        self.update_queue_ui()
        
    def update_queue_ui(self):
        count = len(self.print_queue)
        self.queue_label.configure(text=f"Лист PDF ({count} шт.)")
        self.btn_pdf.configure(state="normal" if count > 0 else "disabled")
        if count > 0:
            self.btn_pdf.configure(text=f"Сгенерировать PDF ({count})")

    def generate_pdf(self):
        if not self.print_queue: return
        images = [item["final_img"] for item in self.print_queue]
        output_file = "badges_print.pdf"
        success = save_to_pdf(images, output_file)
        if success:
            self.status_label.configure(text=f"УРА! PDF сохранен как {output_file}", text_color="green")
            
            # Очищаем очередь после печати
            for item in self.print_queue:
                item["widget"].destroy()
            self.print_queue = []
            self.update_queue_ui()
            
            # Сбрасываем флаги
            for c in self.candidates:
                c["queue_idx"] = None
            
            self.load_candidate()

    def update_buttons(self):
        if not self.edit_mode:
            self.btn_prev.configure(state="normal" if self.current_idx > 0 else "disabled")
            self.btn_next.configure(state="normal" if self.current_idx < len(self.candidates) - 1 else "disabled")

    def prev_candidate(self):
        if self.current_idx > 0:
            self.current_idx -= 1
            self.load_candidate()
            
    def next_candidate(self):
        if self.current_idx < len(self.candidates) - 1:
            self.current_idx += 1
            self.load_candidate()

    def create_mask(self):
        size = self.canvas_size
        outer_radius = size / 2
        inner_radius = 260 
        
        mask = Image.new("RGBA", (size, size), (36, 36, 36, 255))
        alpha = Image.new("L", (size, size), 255)
        alpha_draw = ImageDraw.Draw(alpha)
        
        bbox_outer = [size/2 - outer_radius, size/2 - outer_radius, size/2 + outer_radius, size/2 + outer_radius]
        alpha_draw.ellipse(bbox_outer, fill=150)
        
        bbox_inner = [size/2 - inner_radius, size/2 - inner_radius, size/2 + inner_radius, size/2 + inner_radius]
        alpha_draw.ellipse(bbox_inner, fill=0)
        
        mask.putalpha(alpha)
        return ImageTk.PhotoImage(mask)

    def update_image(self):
        if not self.original_image: return
        w, h = self.original_image.size
        new_w = int(w * self.scale)
        new_h = int(h * self.scale)
        
        resized = self.original_image.resize((new_w, new_h), Image.BILINEAR)
        self.tk_image = ImageTk.PhotoImage(resized)
        
        self.canvas.itemconfig(self.image_id, image=self.tk_image)
        self.canvas.coords(self.image_id, self.offset_x, self.offset_y)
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
        self.canvas.coords(self.image_id, self.offset_x, self.offset_y)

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
    app.geometry("1000x850") 
    
    img_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    editor = BadgeEditor(app, img_path)
    editor.pack(fill="both", expand=True)
    
    app.mainloop()
