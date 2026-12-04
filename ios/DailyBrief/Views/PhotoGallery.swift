import SwiftUI
import UIKit

/// Downloads and caches photos so swiping back and forth doesn't reload them,
/// and so the next stories' photos can be fetched before you get there.
final class ImageLoader: @unchecked Sendable {
    static let shared = ImageLoader()
    private let cache = NSCache<NSURL, UIImage>()

    init() {
        cache.countLimit = 60
    }

    func cached(_ url: URL) -> UIImage? {
        cache.object(forKey: url as NSURL)
    }

    func load(_ url: URL) async -> UIImage? {
        if let image = cached(url) { return image }
        do {
            let (data, response) = try await URLSession.shared.data(from: url)
            guard (response as? HTTPURLResponse)?.statusCode == 200, let image = UIImage(data: data) else {
                return nil
            }
            cache.setObject(image, forKey: url as NSURL)
            return image
        } catch {
            return nil
        }
    }

    func prefetch(_ urls: [URL]) {
        for url in urls where cached(url) == nil {
            Task.detached(priority: .utility) { _ = await self.load(url) }
        }
    }
}

/// The story's photos, one after another, with a slow zoom (a "Ken Burns" effect) so the
/// page feels alive while it is read. Shows nothing until a photo has loaded, so the
/// designed card underneath stays visible if every photo fails.
struct StoryGallery: View {
    let photos: [StoryImage]
    let isActive: Bool
    /// The photo currently on screen, for the credit line.
    @Binding var shown: StoryImage?

    @State private var loaded: [String: UIImage] = [:]
    @State private var index = 0

    static let secondsPerPhoto: Double = 7

    private var available: [StoryImage] {
        photos.filter { loaded[$0.url] != nil }
    }

    var body: some View {
        GeometryReader { geo in
            ZStack {
                if !available.isEmpty {
                    let photo = available[index % available.count]
                    if let image = loaded[photo.url] {
                        PhotoFrame(image: image, size: geo.size, animate: isActive)
                            .id(photo.url)
                            .transition(.opacity)
                    }
                }
            }
            .frame(width: geo.size.width, height: geo.size.height)
            .clipped()
        }
        .task(id: isActive) { await run() }
        .onChange(of: index) { _, _ in updateShown() }
        .onChange(of: loaded.count) { _, _ in updateShown() }
    }

    private func updateShown() {
        let list = available
        shown = list.isEmpty ? nil : list[index % list.count]
    }

    private func run() async {
        for photo in photos where loaded[photo.url] == nil {
            guard let url = URL(string: photo.url) else { continue }
            if let image = ImageLoader.shared.cached(url) {
                loaded[photo.url] = image
            } else if let image = await ImageLoader.shared.load(url) {
                withAnimation(.easeIn(duration: 0.3)) { loaded[photo.url] = image }
            }
        }
        guard isActive else {
            index = 0
            return
        }
        while !Task.isCancelled {
            try? await Task.sleep(for: .seconds(Self.secondsPerPhoto))
            guard !Task.isCancelled, available.count > 1 else { continue }
            withAnimation(.easeInOut(duration: 0.9)) { index = (index + 1) % available.count }
        }
    }
}

/// One photo, laid out for a tall phone screen:
/// - a portrait photo fills the screen;
/// - a landscape photo is shown whole, near the top, over a blurred and darkened copy
///   of itself, so nothing important is cropped away.
struct PhotoFrame: View {
    let image: UIImage
    let size: CGSize
    let animate: Bool

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @AppStorage(ReaderSettings.photoMotionKey) private var photoMotion = true
    @State private var zoomed = false

    private var isPortrait: Bool {
        image.size.height / max(image.size.width, 1) >= 1.15
    }

    var body: some View {
        Group {
            if isPortrait {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFill()
                    .frame(width: size.width, height: size.height)
                    .scaleEffect(zoomed ? 1.12 : 1.0)
                    .clipped()
            } else {
                ZStack(alignment: .top) {
                    Image(uiImage: image)
                        .resizable()
                        .scaledToFill()
                        .frame(width: size.width, height: size.height)
                        .blur(radius: 30)
                        .overlay(Color.black.opacity(0.35))
                        .clipped()
                    Image(uiImage: image)
                        .resizable()
                        .scaledToFit()
                        .frame(width: size.width)
                        .scaleEffect(zoomed ? 1.08 : 1.0)
                        .clipped()
                        .shadow(color: .black.opacity(0.4), radius: 16, y: 8)
                        .padding(.top, max(110, size.height * 0.15))
                }
                .frame(width: size.width, height: size.height)
            }
        }
        .onAppear { startZoom() }
        .onChange(of: animate) { _, on in
            if on { startZoom() } else { zoomed = false }
        }
    }

    private func startZoom() {
        guard animate, photoMotion, !reduceMotion else { return }
        withAnimation(.linear(duration: StoryGallery.secondsPerPhoto + 2)) { zoomed = true }
    }
}
