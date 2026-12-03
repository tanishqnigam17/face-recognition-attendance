
import cv2

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Could not open webcam.")
    exit()

print("Webcam started.")
print("Click the webcam window and press Q to close.")

while True:
    success, frame = camera.read()

    if not success:
        print("Could not read webcam.")
        break

    cv2.imshow("Attendance System", frame)

    # Check keyboard input
    key = cv2.waitKey(1) & 0xFF

    # Press q or Q to close
    if key == ord("q") or key == ord("Q"):
        break

    # Close if the window's X button is clicked
    if cv2.getWindowProperty(
        "Attendance System",
        cv2.WND_PROP_VISIBLE
    ) < 1:
        break

camera.release()
cv2.destroyAllWindows()

print("Webcam closed.")
