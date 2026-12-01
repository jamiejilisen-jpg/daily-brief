import AVFoundation
import Observation

/// Reads stories aloud with the built-in iOS voice and reports which word is being
/// spoken, so the caption bar can highlight it.
@MainActor
@Observable
final class Narrator {
    private(set) var currentID: String?
    private(set) var text = ""
    private(set) var spokenRange: NSRange?
    private(set) var isPaused = false
    private(set) var rate: Float = 1.0

    /// Called with the item id when an item has been read to the end.
    @ObservationIgnored var onFinish: ((String) -> Void)?

    static let rates: [Float] = [1.0, 1.25, 1.5]

    @ObservationIgnored private let synthesizer = AVSpeechSynthesizer()
    @ObservationIgnored private let delegate = SpeechDelegate()
    @ObservationIgnored private var utteranceID: ObjectIdentifier?
    @ObservationIgnored private var offset = 0
    @ObservationIgnored private var restartOnResume = false

    init() {
        synthesizer.delegate = delegate
        delegate.onWord = { [weak self] id, range in self?.handleWord(id, range) }
        delegate.onFinish = { [weak self] id in self?.handleFinish(id) }
        // Plays even with the silent switch on, and lowers other audio while speaking.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
    }

    func play(_ text: String, id: String) {
        currentID = id
        self.text = text
        spokenRange = nil
        isPaused = false
        restartOnResume = false
        start(from: 0)
    }

    func togglePause() {
        isPaused ? resume() : pause()
    }

    func pause() {
        guard currentID != nil, !isPaused else { return }
        synthesizer.pauseSpeaking(at: .word)
        isPaused = true
    }

    func resume() {
        guard currentID != nil, isPaused else { return }
        isPaused = false
        if restartOnResume || !synthesizer.isPaused {
            restartOnResume = false
            start(from: spokenRange?.location ?? 0)
        } else {
            synthesizer.continueSpeaking()
        }
    }

    func cycleRate() {
        let index = Self.rates.firstIndex(of: rate) ?? 0
        rate = Self.rates[(index + 1) % Self.rates.count]
        guard currentID != nil else { return }
        if isPaused {
            restartOnResume = true // apply the new speed when playback resumes
        } else {
            start(from: spokenRange?.location ?? 0)
        }
    }

    func stop() {
        synthesizer.stopSpeaking(at: .immediate)
        utteranceID = nil
        currentID = nil
        spokenRange = nil
        isPaused = false
    }

    private func start(from location: Int) {
        synthesizer.stopSpeaking(at: .immediate)
        let full = text as NSString
        guard location < full.length else { return }
        offset = location
        let utterance = AVSpeechUtterance(string: full.substring(from: location))
        utterance.voice = Self.voice
        utterance.rate = min(AVSpeechUtteranceDefaultSpeechRate * rate, AVSpeechUtteranceMaximumSpeechRate)
        utterance.postUtteranceDelay = 0.6
        utteranceID = ObjectIdentifier(utterance)
        synthesizer.speak(utterance)
    }

    private func handleWord(_ id: ObjectIdentifier, _ range: NSRange) {
        guard id == utteranceID else { return }
        spokenRange = NSRange(location: range.location + offset, length: range.length)
    }

    private func handleFinish(_ id: ObjectIdentifier) {
        guard id == utteranceID, let finished = currentID else { return }
        utteranceID = nil
        onFinish?(finished)
    }

    /// The best English voice installed: Premium > Enhanced > default, US English first.
    static let voice: AVSpeechSynthesisVoice? = {
        let english = AVSpeechSynthesisVoice.speechVoices().filter {
            $0.language.hasPrefix("en")
                && !$0.voiceTraits.contains(.isNoveltyVoice)
                && !$0.voiceTraits.contains(.isPersonalVoice)
        }
        let best = english.max { a, b in
            (a.quality.rawValue, a.language == "en-US" ? 1 : 0) < (b.quality.rawValue, b.language == "en-US" ? 1 : 0)
        }
        return best ?? AVSpeechSynthesisVoice(language: "en-US")
    }()

    static var voiceDescription: String {
        guard let voice else { return "System default" }
        let quality: String
        switch voice.quality {
        case .premium: quality = "Premium"
        case .enhanced: quality = "Enhanced"
        default: quality = "Standard"
        }
        return "\(voice.name) (\(quality))"
    }
}

/// AVSpeechSynthesizer calls back on its own schedule; forward to the main actor.
private final class SpeechDelegate: NSObject, AVSpeechSynthesizerDelegate {
    var onWord: (@MainActor (ObjectIdentifier, NSRange) -> Void)?
    var onFinish: (@MainActor (ObjectIdentifier) -> Void)?

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer,
                           willSpeakRangeOfSpeechString characterRange: NSRange,
                           utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor in self.onWord?(id, characterRange) }
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor in self.onFinish?(id) }
    }
}
