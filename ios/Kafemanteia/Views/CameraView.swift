import AVFoundation
import SwiftUI

/// Apple's own camera. The photo comes back to the app and is not saved.
struct CameraView: UIViewControllerRepresentable {
    let done: (UIImage?) -> Void
    static var exists: Bool { UIImagePickerController.isSourceTypeAvailable(.camera) }
    /// Asks for permission the first time.
    static func allowed() async -> Bool { await AVCaptureDevice.requestAccess(for: .video) }

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let c = UIImagePickerController(); c.sourceType = .camera; c.cameraFlashMode = .off; c.delegate = context.coordinator; return c
    }
    func updateUIViewController(_ c: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let done: (UIImage?) -> Void
        init(done: @escaping (UIImage?) -> Void) { self.done = done }
        func imagePickerController(_ c: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) { done(info[.originalImage] as? UIImage) }
        func imagePickerControllerDidCancel(_ c: UIImagePickerController) { done(nil) }
    }
}
