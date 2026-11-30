import cv2
import os
import time
from datetime import datetime
from collections import deque
from ultralytics import YOLO
from config import RTSP_URL
from integrations.telegram_bot import send_telegram_video

class HybridRoomTracker:
    def __init__(self):
        self.model = YOLO('yolov8n.pt')
        self.video_dir = "videos/"
        os.makedirs(self.video_dir, exist_ok=True)
            
    def run(self):
        print("Запуск камеры... (Нажми 'q' на англ. раскладке для выхода)")
        results = self.model.track(source=RTSP_URL, stream=True, tracker="botsort.yaml", persist=True, classes=[0], verbose=False)
        
        active_sessions = {}
        fps = 20.0
        fourcc = cv2.VideoWriter_fourcc(*'mp4v') 

        for r in results:
            frame = r.orig_img.copy()
            current_ids = []
            
            if r.boxes is not None and r.boxes.id is not None:
                boxes = r.boxes.xyxy.cpu().numpy()
                track_ids = r.boxes.id.cpu().numpy()
                
                for box, track_id in zip(boxes, track_ids):
                    track_id = int(track_id)
                    current_ids.append(track_id)
                    x1, y1, x2, y2 = map(int, box)
                    
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, f"ID: {track_id}", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    
                    # 1. НОВЫЙ ЧЕЛОВЕК ЗАШЕЛ (Запоминаем время)
                    if track_id not in active_sessions:
                        now = datetime.now()
                        print(f"[INFO] ID {track_id} зашел. Пишем 3 сек входа...")
                        entry_path = os.path.join(self.video_dir, f"entry_id{track_id}_{int(time.time())}.mp4")
                        writer = cv2.VideoWriter(entry_path, fourcc, fps, (frame.shape[1], frame.shape[0]))
                        
                        active_sessions[track_id] = {
                            'entry_time': now, # Сохраняем точное время входа
                            'entry_writer': writer,
                            'entry_path': entry_path,
                            'entry_frames_left': 60, 
                            'exit_buffer': deque(maxlen=60), 
                            'missing_frames': 0
                        }
                    else:
                        active_sessions[track_id]['missing_frames'] = 0
                        
                    active_sessions[track_id]['exit_buffer'].append(frame.copy())

            # 2. ОБРАБОТКА ЗАПИСЕЙ И ВЫХОДА
            for tid in list(active_sessions.keys()):
                session = active_sessions[tid]
                
                # Запись входа
                if session['entry_frames_left'] > 0:
                    session['entry_writer'].write(frame)
                    session['entry_frames_left'] -= 1
                    
                    if session['entry_frames_left'] == 0:
                        session['entry_writer'].release()
                        entry_time_str = session['entry_time'].strftime("%H:%M:%S")
                        
                        # Сообщение о входе
                        caption = f"🟢 <b>Вход!</b>\n👤 ID: {tid}\n🕒 Время: {entry_time_str}"
                        print(f"[TG] Отправка видео ВХОДА для ID {tid}...")
                        send_telegram_video(session['entry_path'], caption)

                # Проверка выхода
                if tid not in current_ids:
                    session['missing_frames'] += 1
                    
                    if session['missing_frames'] > 30:
                        exit_now = datetime.now()
                        entry_time = session['entry_time']
                        
                        # Математика времени пребывания
                        duration = exit_now - entry_time
                        total_seconds = int(duration.total_seconds())
                        minutes = total_seconds // 60
                        seconds = total_seconds % 60
                        time_spent = f"{minutes} мин {seconds} сек" if minutes > 0 else f"{seconds} сек"

                        print(f"[INFO] ID {tid} вышел. Собираем видео ухода из буфера памяти...")
                        
                        exit_path = os.path.join(self.video_dir, f"exit_id{tid}_{int(time.time())}.mp4")
                        exit_writer = cv2.VideoWriter(exit_path, fourcc, fps, (frame.shape[1], frame.shape[0]))
                        
                        for buf_frame in session['exit_buffer']:
                            exit_writer.write(buf_frame)
                        exit_writer.release()
                        
                        entry_time_str = entry_time.strftime("%H:%M:%S")
                        exit_time_str = exit_now.strftime("%H:%M:%S")
                        
                        # Сообщение о выходе со всей статистикой
                        caption = (f"🔴 <b>Выход!</b>\n"
                                   f"👤 ID: {tid}\n"
                                   f"📥 Зашел: {entry_time_str}\n"
                                   f"📤 Вышел: {exit_time_str}\n"
                                   f"⏳ Пробыл внутри: {time_spent}")
                        
                        print(f"[TG] Отправка видео ВЫХОДА для ID {tid}...")
                        send_telegram_video(exit_path, caption)
                        
                        del active_sessions[tid]

            cv2.imshow("SmartOffice MVP", frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
        for tid, session in active_sessions.items():
            if session['entry_frames_left'] > 0:
                session['entry_writer'].release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    tracker = HybridRoomTracker()
    tracker.run()