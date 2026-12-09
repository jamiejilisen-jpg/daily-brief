import AVFoundation
import Observation

/// Reads feed items aloud. Plays the recorded voice-over when the edition has one;
/// otherwise (or if the recording can't load) uses the iPhone's built-in voice.
/// Publishes which word is being spoken so the caption bar can highlight it.
@MainActor
@Observable
final class Narrator {
    private(set) var currentID: String?
    private(set) var text = ""
    private(set) var spokenRange: NSRange?
    private(set) var isPaused = false
    private(set) var rate: Float = Float(ReaderSettings.savedSpeed)

    /// Called with the item id when an item has been read to the end.
    @ObservationIgnored var onFinish: ((String) -> Void)?


    // Built-in voice
    @ObservationIgnored private let synthesizer = AVSpeechSynthesizer()
    @ObservationIgnored private let delegate = SpeechDelegate()
    @ObservationIgnored private var utteranceID: ObjectIdentifier?
    @ObservationIgnored private var offset = 0
    @ObservationIgnored private var restartOnResume = false

    // Recorded voice-over
    @ObservationIgnored private var player: AVPlayer?
    @ObservationIgnored private var timeObserver: Any?
    @ObservationIgnored private var endObserver: NSObjectProtocol?
    @ObservationIgnored private var statusObservation: NSKeyValueObservation?
    @ObservationIgnored private var wordStarts: [NSRange] = []
    @ObservationIgnored private var clip: AudioClip?
    @ObservationIgnored private var language = "en"

    init() {
        synthesizer.delegate = delegate
        delegate.onWord = { [weak self] id, range in self?.handleWord(id, range) }
        delegate.onFinish = { [weak self] id in self?.handleSpeechFinish(id) }
        // Plays even with the silent switch on, and lowers other audio while speaking.
        // Set up off the main thread: these calls can block, which would freeze the screen.
        Task.detached(priority: .userInitiated) {
            let session = AVAudioSession.sharedInstance()
            try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
            try? session.setActive(true)
        }
    }

    func play(_ text: String, id: String, audio: AudioClip?, language: String = "en") {
        stopEngines()
        clip = audio
        self.language = language
        currentID = id
        self.text = text
        spokenRange = nil
        isPaused = false
        restartOnResume = false
        if let audioURL = audio?.resolvedURL {
            startRecording(audioURL)
        } else {
            startSpeech(from: 0)
        }
    }

    func togglePause() {
        if isPaused { resume() } else { pause() }
    }

    func pause() {
        guard currentID != nil, !isPaused else { return }
        if let player {
            player.pause()
        } else {
            synthesizer.pauseSpeaking(at: .word)
        }
        isPaused = true
    }

    func resume() {
        guard currentID != nil, isPaused else { return }
        isPaused = false
        if let player {
            player.playImmediately(atRate: rate)
        } else if restartOnResume || !synthesizer.isPaused {
            restartOnResume = false
            startSpeech(from: spokenRange?.location ?? 0)
        } else {
            synthesizer.continueSpeaking()
        }
    }

    /// The speed button: next quick speed (0.75× → 1× → 1.25× → 1.5× → 0.75×), saved as the default.
    func cycleRate() {
        let quick = ReaderSettings.quickSpeeds.map { Float($0) }
        let next = quick.first { $0 > rate + 0.01 } ?? quick[0]
        UserDefaults.standard.set(Double(next), forKey: ReaderSettings.speedKey)
        setRate(next)
    }

    func setRate(_ newRate: Float) {
        guard abs(newRate - rate) > 0.001 else { return }
        rate = newRate
        guard currentID != nil else { return }
        if let player {
            player.defaultRate = rate
            if !isPaused { player.rate = rate }
        } else if isPaused {
            restartOnResume = true // apply the new speed when playback resumes
        } else {
            startSpeech(from: spokenRange?.location ?? 0)
        }
    }

    func stop() {
        stopEngines()
        currentID = nil
        spokenRange = nil
        isPaused = false
    }

    // MARK: Recorded voice-over

    private func startRecording(_ url: URL) {
        wordStarts = Self.wordRanges(in: text)
        let item = AVPlayerItem(url: url)
        item.audioTimePitchAlgorithm = .timeDomain // natural-sounding speech at 1.25x / 1.5x
        let player = AVPlayer(playerItem: item)
        player.defaultRate = rate
        self.player = player

        timeObserver = player.addPeriodicTimeObserver(
            forInterval: CMTime(seconds: 0.12, preferredTimescale: 600), queue: .main
        ) { [weak self] time in
            MainActor.assumeIsolated { self?.updateCaption(at: time) }
        }
        endObserver = NotificationCenter.default.addObserver(
            forName: AVPlayerItem.didPlayToEndTimeNotification, object: item, queue: .main
        ) { [weak self] _ in
            MainActor.assumeIsolated { self?.handleRecordingFinish() }
        }
        statusObservation = item.observe(\.status) { [weak self] item, _ in
            guard item.status == .failed else { return }
            Task { @MainActor in self?.fallBackToSpeech() }
        }
        player.playImmediately(atRate: rate)
    }

    /// Captions for recordings: use the sentence timings when the edition has them,
    /// otherwise estimate the spoken word from overall playback progress.
    private func updateCaption(at time: CMTime) {
        guard !wordStarts.isEmpty, time.isNumeric else { return }
        let target: Int
        if let position = clip?.textPosition(at: time.seconds) {
            target = position
        } else {
            guard let duration = player?.currentItem?.duration, duration.isNumeric, duration.seconds > 0
            else { return }
            let progress = min(max(time.seconds / duration.seconds, 0), 1)
            target = Int(progress * Double((text as NSString).length))
        }
        let word = wordStarts.last { $0.location <= target } ?? wordStarts[0]
        if spokenRange != word { spokenRange = word }
    }

    private func handleRecordingFinish() {
        guard let finished = currentID else { return }
        stopEngines()
        onFinish?(finished)
    }

    /// The recording couldn't load (offline, missing file): read the item with the built-in voice.
    private func fallBackToSpeech() {
        guard player != nil, currentID != nil else { return }
        stopEngines()
        if !isPaused { startSpeech(from: 0) } else { restartOnResume = true }
    }

    private func stopEngines() {
        synthesizer.stopSpeaking(at: .immediate)
        utteranceID = nil
        if let player {
            player.pause()
            if let timeObserver { player.removeTimeObserver(timeObserver) }
        }
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        statusObservation?.invalidate()
        player = nil
        timeObserver = nil
        endObserver = nil
        statusObservation = nil
    }

    static func wordRanges(in text: String) -> [NSRange] {
        var ranges: [NSRange] = []
        let ns = text as NSString
        var location = 0
        while location < ns.length {
            let rest = NSRange(location: location, length: ns.length - location)
            let start = ns.rangeOfCharacter(from: .whitespacesAndNewlines.inverted, options: [], range: rest)
            guard start.location != NSNotFound else { break }
            let afterStart = NSRange(location: start.location, length: ns.length - start.location)
            let end = ns.rangeOfCharacter(from: .whitespacesAndNewlines, options: [], range: afterStart)
            let endLocation = end.location == NSNotFound ? ns.length : end.location
            ranges.append(NSRange(location: start.location, length: endLocation - start.location))
            location = endLocation
        }
        return ranges
    }

    // MARK: Built-in voice

    private func startSpeech(from location: Int) {
        synthesizer.stopSpeaking(at: .immediate)
        let full = text as NSString
        guard location < full.length else { return }
        offset = location
        let utterance = AVSpeechUtterance(string: full.substring(from: location))
        utterance.voice = Self.voice(for: language)
        utterance.rate = min(AVSpeechUtteranceDefaultSpeechRate * rate, AVSpeechUtteranceMaximumSpeechRate)
        utterance.postUtteranceDelay = 0.6
        utteranceID = ObjectIdentifier(utterance)
        synthesizer.speak(utterance)
    }

    private func handleWord(_ id: ObjectIdentifier, _ range: NSRange) {
        guard id == utteranceID else { return }
        spokenRange = NSRange(location: range.location + offset, length: range.length)
    }

    private func handleSpeechFinish(_ id: ObjectIdentifier) {
        guard id == utteranceID, let finished = currentID else { return }
        utteranceID = nil
        onFinish?(finished)
    }

    /// The best installed voice for a language: Premium > Enhanced > default,
    /// US English and Netherlands Dutch first.
    static func voice(for language: String) -> AVSpeechSynthesisVoice? {
        if let cached = voices[language] { return cached }
        let preferred = language == "nl" ? "nl-NL" : "en-US"
        let candidates = AVSpeechSynthesisVoice.speechVoices().filter {
            $0.language.hasPrefix(language)
                && !$0.voiceTraits.contains(.isNoveltyVoice)
                && !$0.voiceTraits.contains(.isPersonalVoice)
        }
        let best = candidates.max { a, b in
            (a.quality.rawValue, a.language == preferred ? 1 : 0) < (b.quality.rawValue, b.language == preferred ? 1 : 0)
        } ?? AVSpeechSynthesisVoice(language: preferred)
        voices[language] = best
        return best
    }

    private static var voices: [String: AVSpeechSynthesisVoice?] = [:]

    static var voiceDescription: String {
        guard let voice = voice(for: "en") else { return "System default" }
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
