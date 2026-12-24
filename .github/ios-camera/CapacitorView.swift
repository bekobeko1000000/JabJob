// Only for the "iOS camera check" workflow: the app's own view plus a probe that asks for the camera
// and microphone on the server's page, the way Recorder.tsx does, and writes the answer to a file.
import SwiftUI
import Capacitor
import AVFoundation
import WebKit

final class ProbeController: CAPBridgeViewController, WKScriptMessageHandler {
    override func capacitorDidLoad() {
        let env = ProcessInfo.processInfo.environment
        let want = env["PROBE"] ?? "{video:{facingMode:'user',width:{ideal:720},height:{ideal:1280}},audio:true}"
        note("native camera=\(AVCaptureDevice.authorizationStatus(for: .video).rawValue) mic=\(AVCaptureDevice.authorizationStatus(for: .audio).rawValue)"
            + " plist=\(Bundle.main.object(forInfoDictionaryKey: "NSCameraUsageDescription") != nil)")
        let js = """
        (() => {
          if (location.hostname !== 'app.jabjobs.com') return;
          const say = (m) => window.webkit.messageHandlers.probe.postMessage(m);
          say('page secure=' + isSecureContext + ' mediaDevices=' + !!navigator.mediaDevices + ' visible=' + document.visibilityState + ' ua=' + navigator.userAgent);
          if (!navigator.mediaDevices) return;
          setTimeout(() => {
            let done = false;
            navigator.mediaDevices.getUserMedia(\(want)).then(
              (s) => { done = true; say('OPENED ' + s.getTracks().map((x) => x.kind).join('+')); },
              (e) => { done = true; say('REFUSED ' + e.name + ': ' + e.message); });
            setTimeout(() => done || say('WAITING (the phone is asking)'), 8000);
          }, 2000);
        })();
        """
        webView?.configuration.userContentController.add(self, name: "probe")
        webView?.configuration.userContentController.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentEnd, forMainFrameOnly: true))
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        note("\(message.body)")
    }

    private func note(_ text: String) {
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("probe.txt")
        let old = (try? String(contentsOf: url, encoding: .utf8)) ?? ""
        try? (old + text + "\n").write(to: url, atomically: true, encoding: .utf8)
    }
}

public struct CapacitorView: UIViewControllerRepresentable {
    public func makeUIViewController(context: Context) -> CAPBridgeViewController { ProbeController() }
    public func updateUIViewController(_ vc: CAPBridgeViewController, context: Context) {}
}
