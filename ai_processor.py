import cv2
import numpy as np
import urllib.request
import os

class FaceAnalyzer:
    def __init__(self):
        # Для гарантированного качества мы используем Deep Learning модель от OpenCV (DNN)
        # Она находит лица гораздо точнее, чем устаревшие каскады Хаара (не путает лампы с лицами).
        self.model_dir = "models"
        if not os.path.exists(self.model_dir):
            os.makedirs(self.model_dir)

        self.prototxt_path = os.path.join(self.model_dir, "deploy.prototxt")
        self.model_path = os.path.join(self.model_dir, "res10_300x300_ssd_iter_140000.caffemodel")

        self._download_models_if_needed()

        # Инициализация нейросети
        self.net = cv2.dnn.readNetFromCaffe(self.prototxt_path, self.model_path)

    def _download_models_if_needed(self):
        # Ссылки на официальные веса OpenCV
        prototxt_url = "https://raw.githubusercontent.com/opencv/opencv/master/samples/dnn/face_detector/deploy.prototxt"
        model_url = "https://raw.githubusercontent.com/opencv/opencv_3rdparty/dnn_samples_face_detector_20170830/res10_300x300_ssd_iter_140000.caffemodel"

        if not os.path.exists(self.prototxt_path) or os.path.getsize(self.prototxt_path) < 1000:
            print("Скачиваю файл архитектуры модели (deploy.prototxt)...")
            urllib.request.urlretrieve(prototxt_url, self.prototxt_path)
            
        if not os.path.exists(self.model_path) or os.path.getsize(self.model_path) < 10000000:
            print("Скачиваю веса нейросети (~10MB, res10_300x300_ssd_iter_140000.caffemodel)...")
            urllib.request.urlretrieve(model_url, self.model_path)
            print("Готово!")

    def analyze_image(self, image_path, target_face_area=520, canvas_size=650):
        image = cv2.imread(image_path)
        if image is None:
            print(f"Ошибка загрузки изображения: {image_path}")
            return None, []

        h, w = image.shape[:2]
        
        # Подготовка изображения для нейросети
        blob = cv2.dnn.blobFromImage(image, 1.0, (300, 300), (104.0, 177.0, 123.0))
        self.net.setInput(blob)
        detections = self.net.forward()

        face_list = []
        # Разбираем результаты (detections.shape = [1, 1, N, 7])
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            
            # Порог уверенности 50% отсеет весь мусор и светильники
            if confidence > 0.5:
                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                (x_min, y_min, x_max, y_max) = box.astype("int")
                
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

        # 2. Парные значки (соседние лица)
        for i in range(len(face_list) - 1):
            f1 = face_list[i]
            f2 = face_list[i+1]
            min_x = min(f1["x"], f2["x"])
            min_y = min(f1["y"], f2["y"])
            max_x = max(f1["x"]+f1["w"], f2["x"]+f2["w"])
            max_y = max(f1["y"]+f1["h"], f2["y"]+f2["h"])
            
            sf, off, center = calc_transform(min_x, min_y, max_x, max_y, padding=1.4)
            candidates.append({
                "type": "pair",
                "desc": f"Pair ({i+1} + {i+2})",
                "scale_factor": sf,
                "offset": off,
                "center": center,
                "bbox": (min_x, min_y, max_x, max_y),
                "color": (0, 255, 255) # Желтый
            })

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
