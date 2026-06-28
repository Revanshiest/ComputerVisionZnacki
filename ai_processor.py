import cv2
import numpy as np
import urllib.request
import os

class FaceAnalyzer:
    def __init__(self):
        # Используем современную легковесную модель YuNet (ONNX) от OpenCV.
        # Она весит всего ~1.5 МБ, отлично находит лица под углом и работает очень быстро на процессоре.
        self.model_dir = "models"
        if not os.path.exists(self.model_dir):
            os.makedirs(self.model_dir)

        self.model_path = os.path.join(self.model_dir, "face_detection_yunet_2023mar.onnx")
        self._download_models_if_needed()

        # Инициализация нейросети (размер будет обновляться для каждого фото)
        self.detector = cv2.FaceDetectorYN.create(
            self.model_path,
            "",
            (320, 320),
            0.8,  # Порог уверенности (снизили до 0.4 для лучшей чувствительности, ложные можно скипать)
            0.3,  # NMS порог
            5000  # top_k
        )

    def _download_models_if_needed(self):
        model_url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
        
        if not os.path.exists(self.model_path) or os.path.getsize(self.model_path) < 100000:
            print("Скачиваю веса современной нейросети YuNet (~1.5MB)...")
            try:
                # Добавляем заголовки, чтобы GitHub не блокировал скачивание
                req = urllib.request.Request(model_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req) as response, open(self.model_path, 'wb') as out_file:
                    out_file.write(response.read())
                print("Готово!")
            except Exception as e:
                print(f"Ошибка скачивания: {e}")

    def analyze_image(self, image_path, target_face_area=520, canvas_size=650):
        # Решение проблемы с кириллицей в путях файлов для OpenCV на Windows
        image_stream = np.fromfile(image_path, np.uint8)
        image = cv2.imdecode(image_stream, cv2.IMREAD_COLOR)
        if image is None:
            print(f"Ошибка загрузки изображения: {image_path}")
            return None, []

        h, w = image.shape[:2]
        
        # Устанавливаем размер изображения для детектора
        self.detector.setInputSize((w, h))
        
        _, faces = self.detector.detect(image)
        
        face_list = []
        if faces is not None:
            for face in faces:
                x_min, y_min, fw, fh = face[0:4].astype(int)
                x_max, y_max = x_min + fw, y_min + fh
                
                # Защита от выхода за границы кадра
                x_min, y_min = max(0, x_min), max(0, y_min)
                x_max, y_max = min(w, x_max), min(h, y_max)
                
                fw = x_max - x_min
                fh = y_max - y_min
                
                if fw > 10 and fh > 10: # Игнорируем микро-ошибки
                    face_list.append({"x": x_min, "y": y_min, "w": fw, "h": fh, "cx": x_min + fw/2, "cy": y_min + fh/2})

        candidates = []

        def calc_transform(min_x, min_y, max_x, max_y, padding=1.6):
            faces_w = max_x - min_x
            faces_h = max_y - min_y
            
            if faces_w <= 0 or faces_h <= 0:
                sf = target_face_area / min(h, w)
                return sf, (0, 0), (w/2, h/2)

            max_dim = max(faces_w, faces_h)
            padded_dim = max_dim * padding
            
            sf = target_face_area / padded_dim
            
            center_x = min_x + faces_w / 2
            center_y = min_y + faces_h / 2
            
            off_x = (canvas_size / 2) - (center_x * sf)
            off_y = (canvas_size / 2) - (center_y * sf)
            
            return sf, (off_x, off_y), (center_x, center_y)

        # Если лиц нет вообще
        if len(face_list) == 0:
            sf = target_face_area / min(h, w)
            off_x = (canvas_size - w * sf) / 2
            off_y = (canvas_size - h * sf) / 2
            candidates.append({
                "type": "full",
                "desc": "Full Image",
                "scale_factor": sf,
                "offset": (off_x, off_y),
                "center": (w/2, h/2),
                "bbox": (0, 0, w, h)
            })
            return image, candidates

        # Сортируем СЛЕВА НАПРАВО по X
        face_list.sort(key=lambda f: f["cx"])

        # 1. Одиночные значки (каждое лицо отдельно)
        for i, f in enumerate(face_list):
            sf, off, center = calc_transform(f["x"], f["y"], f["x"]+f["w"], f["y"]+f["h"], padding=2.0)
            candidates.append({
                "type": "single",
                "desc": f"Single ({i+1})",
                "scale_factor": sf,
                "offset": off,
                "center": center,
                "bbox": (f["x"], f["y"], f["x"]+f["w"], f["y"]+f["h"]),
                "color": (255, 0, 0) # Синий
            })

        # 2. Парные значки (отключены по просьбе пользователя)

        # 3. Общая группа (если лиц больше 2)
        if len(face_list) > 2:
            min_x = min(f["x"] for f in face_list)
            min_y = min(f["y"] for f in face_list)
            max_x = max(f["x"]+f["w"] for f in face_list)
            max_y = max(f["y"]+f["h"] for f in face_list)
            
            sf, off, center = calc_transform(min_x, min_y, max_x, max_y, padding=1.2)
            candidates.append({
                "type": "group",
                "desc": "Group",
                "scale_factor": sf,
                "offset": off,
                "center": center,
                "bbox": (min_x, min_y, max_x, max_y),
                "color": (0, 255, 0) # Зеленый
            })

        return image, candidates

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Использование: python ai_processor.py <путь_к_фото>")
    else:
        photo_path = sys.argv[1]
        if os.path.exists(photo_path):
            analyzer = FaceAnalyzer()
            img, candidates = analyzer.analyze_image(photo_path)
            
            if img is not None:
                debug_img = img.copy()
                
                print(f"Найдено вариантов (кандидатов): {len(candidates)}")
                for c in candidates:
                    print(f"- {c['desc']}: Зум {c['scale_factor']:.2f}")
                    
                    if "bbox" in c and "color" in c:
                        x1, y1, x2, y2 = c["bbox"]
                        color = c["color"]
                        cx, cy = int(c["center"][0]), int(c["center"][1])
                        
                        cv2.rectangle(debug_img, (x1, y1), (x2, y2), color, 2)
                        cv2.circle(debug_img, (cx, cy), 8, color, -1)
                        
                        # Заменил русский текст на английский, чтобы cv2.putText не рисовал вопросики ???
                        cv2.putText(debug_img, c["desc"], (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

                h, w = debug_img.shape[:2]
                max_display = 900
                if max(h, w) > max_display:
                    s = max_display / max(h, w)
                    display_img = cv2.resize(debug_img, (0,0), fx=s, fy=s)
                else:
                    display_img = debug_img
                    
                cv2.imshow("All Candidates (DNN)", display_img)
                cv2.waitKey(0)
                cv2.destroyAllWindows()
