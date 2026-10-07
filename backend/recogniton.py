import os, cv2, numpy as np
from insightface.app import FaceAnalysis

# load the model (downloads ~300MB 'buffalo_l' pack on first run — one time)
app = FaceAnalysis(name="buffalo_l")
app.prepare(ctx_id=-1)          # -1 = CPU. Use 0 later for GPU.

# ENROLL
known_names, known_vectors = [], []
for name in os.listdir("known_faces"):
    for file in os.listdir(f"known_faces/{name}"):
        img = cv2.imread(f"known_faces/{name}/{file}")
        faces = app.get(img)
        if faces:
            known_names.append(name)
            known_vectors.append(faces[0].normed_embedding)   # 512-dim vector

# RECOGNIZE
frame = cv2.imread("camera_frame.jpg")
for face in app.get(frame):
    sims = [np.dot(face.normed_embedding, v) for v in known_vectors]
    best = int(np.argmax(sims))
    print(known_names[best] if sims[best] > 0.4 else "Unknown")