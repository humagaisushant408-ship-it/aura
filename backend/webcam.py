import os, cv2, numpy as np
from insightface.app import FaceAnalysis

app = FaceAnalysis(name="buffalo_l")
app.prepare(ctx_id=-1)

# ENROLL
known_names, known_vectors = [], []
for name in os.listdir("known_faces"):
    for file in os.listdir(f"known_faces/{name}"):
        img = cv2.imread(f"known_faces/{name}/{file}")
        faces = app.get(img)
        if faces:
            known_names.append(name)
            known_vectors.append(faces[0].normed_embedding)

if not known_vectors:
    raise SystemExit("No faces enrolled — check known_faces/<name>/ has photos")

# LOOK until a face is found, identify it, stop
cam = cv2.VideoCapture(0)
result = None

while result is None:
    ok, frame = cam.read()
    if not ok:
        continue

    faces = app.get(frame)
    if faces:                                    # saw at least one face
        face = faces[0]
        sims = [np.dot(face.normed_embedding, v) for v in known_vectors]
        best = int(np.argmax(sims))
        result = known_names[best] if sims[best] > 0.4 else "Unknown"

cam.release()
print(result)