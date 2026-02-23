const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");

const statusBox = document.getElementById("statusBox");
const loader = document.getElementById("loader");

const toastEl = document.getElementById("toast");
const toastBody = toastEl.querySelector(".toast-body");
const toast = new bootstrap.Toast(toastEl, { autohide: false });

let detecting = true;   // control loop
let alreadyShown = false;

navigator.mediaDevices.getUserMedia({ video: true })
.then(stream => video.srcObject = stream);

// MAIN DETECTION LOOP (CONTROLLED)
function detectFace() {
    if (!detecting) return;

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    ctx.drawImage(video, 0, 0);

    const image = canvas.toDataURL("image/jpeg");

    fetch("/verify_face", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image })
    })
    .then(res => res.json())
    .then(data => {

        if (data.status === "marked" || data.status === "already") {

            detecting = false;   // STOP LOOP

            // Remove spinner
            loader.remove();

            // Show permanent status text
            statusBox.innerHTML = `
                <div class="fs-5 fw-semibold text-success">
                    ${data.name} | ${data.roll}
                </div>
                <div class="text-muted mt-1">
                    ${data.status === "marked"
                        ? "Attendance marked successfully"
                        : "Attendance already marked today"}
                </div>
            `;

            // Show toast ONCE
            if (!alreadyShown) {
                toastEl.className = "toast text-white bg-success border-0";
                toastBody.innerText =
                    data.status === "marked"
                        ? "Attendance marked"
                        : "Already marked today";

                toast.show();
                alreadyShown = true;
            }
        }
        else {
            // Continue detecting
            setTimeout(detectFace, 1200);
        }
    })
    .catch(() => {
        setTimeout(detectFace, 1200);
    });
}

// START detection ONCE when page loads
setTimeout(detectFace, 1000);
