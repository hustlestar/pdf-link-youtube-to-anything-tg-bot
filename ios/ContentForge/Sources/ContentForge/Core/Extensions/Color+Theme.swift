import SwiftUI

// MARK: - Spacing Scale

enum Spacing {
    static let xxs: CGFloat = 4
    static let xs: CGFloat = 8
    static let sm: CGFloat = 12
    static let md: CGFloat = 16
    static let lg: CGFloat = 20
    static let xl: CGFloat = 24
    static let xxl: CGFloat = 32
}

// MARK: - Corner Radius

enum Radius {
    static let sm: CGFloat = 6
    static let md: CGFloat = 12
    static let lg: CGFloat = 16
}

// MARK: - Adaptive Color Palette

extension Color {

    // Backgrounds
    static let appBackground = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x0A/255.0, green: 0x0A/255.0, blue: 0x0F/255.0, alpha: 1)
            : UIColor(red: 0xF5/255.0, green: 0xF7/255.0, blue: 0xFA/255.0, alpha: 1)
    })

    static let surfacePrimary = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x1A/255.0, green: 0x1A/255.0, blue: 0x2E/255.0, alpha: 1)
            : UIColor.white
    })

    static let surfaceSecondary = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x16/255.0, green: 0x21/255.0, blue: 0x3E/255.0, alpha: 1)
            : UIColor(red: 0xF0/255.0, green: 0xF1/255.0, blue: 0xF3/255.0, alpha: 1)
    })

    static let cardBackground = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x1A/255.0, green: 0x1A/255.0, blue: 0x2E/255.0, alpha: 1)
            : UIColor.white
    })

    static let borderColor = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x2A/255.0, green: 0x2A/255.0, blue: 0x4A/255.0, alpha: 1)
            : UIColor(red: 0xE2/255.0, green: 0xE4/255.0, blue: 0xE9/255.0, alpha: 1)
    })

    // Accents (same in both modes)
    static let accentCyan = Color(hex: 0x00D4FF)
    static let accentPurple = Color(hex: 0xA855F7)
    static let accentGreen = Color(hex: 0x22C55E)
    static let accentRed = Color(hex: 0xEF4444)
    static let accentYellow = Color(hex: 0xFBBF24)

    // Text
    static let textPrimary = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0xF1/255.0, green: 0xF5/255.0, blue: 0xF9/255.0, alpha: 1)
            : UIColor(red: 0x0F/255.0, green: 0x17/255.0, blue: 0x2A/255.0, alpha: 1)
    })

    static let textSecondary = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x94/255.0, green: 0xA3/255.0, blue: 0xB8/255.0, alpha: 1)
            : UIColor(red: 0x64/255.0, green: 0x74/255.0, blue: 0x8B/255.0, alpha: 1)
    })

    static let textTertiary = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0x6B/255.0, green: 0x7B/255.0, blue: 0x8D/255.0, alpha: 1)
            : UIColor(red: 0x94/255.0, green: 0xA3/255.0, blue: 0xB8/255.0, alpha: 1)
    })

    // Hex initializer
    init(hex: UInt, opacity: Double = 1.0) {
        self.init(
            red: Double((hex >> 16) & 0xFF) / 255.0,
            green: Double((hex >> 8) & 0xFF) / 255.0,
            blue: Double(hex & 0xFF) / 255.0,
            opacity: opacity
        )
    }
}

// MARK: - Gradients

extension LinearGradient {
    static let neonGradient = LinearGradient(
        colors: [.accentCyan, .accentPurple],
        startPoint: .leading,
        endPoint: .trailing
    )

    static let neonGradientVertical = LinearGradient(
        colors: [.accentCyan, .accentPurple],
        startPoint: .top,
        endPoint: .bottom
    )
}

// MARK: - Glass Card Modifier

struct GlassCard: ViewModifier {
    var cornerRadius: CGFloat = Radius.lg

    func body(content: Content) -> some View {
        content
            .background(Color.surfacePrimary.opacity(0.85))
            .clipShape(RoundedRectangle(cornerRadius: cornerRadius))
            .overlay(
                RoundedRectangle(cornerRadius: cornerRadius)
                    .stroke(Color.borderColor, lineWidth: 0.5)
            )
    }
}

extension View {
    func glassCard(cornerRadius: CGFloat = Radius.lg) -> some View {
        modifier(GlassCard(cornerRadius: cornerRadius))
    }
}

// MARK: - Gradient Button Style

struct NeonButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .fontWeight(.semibold)
            .foregroundStyle(.white)
            .padding(.horizontal, Spacing.lg)
            .padding(.vertical, Spacing.sm)
            .background(LinearGradient.neonGradient)
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .opacity(configuration.isPressed ? 0.8 : 1.0)
            .scaleEffect(configuration.isPressed ? 0.97 : 1.0)
            .animation(.easeInOut(duration: 0.15), value: configuration.isPressed)
    }
}

extension ButtonStyle where Self == NeonButtonStyle {
    static var neon: NeonButtonStyle { NeonButtonStyle() }
}

// MARK: - Section Header

struct DarkSectionHeader: View {
    let title: String

    var body: some View {
        Text(title.uppercased())
            .font(.caption)
            .fontWeight(.semibold)
            .foregroundStyle(Color.textSecondary)
            .tracking(1.2)
    }
}

// MARK: - Glow Effect

extension View {
    func neonGlow(_ color: Color, radius: CGFloat = 8) -> some View {
        self.shadow(color: color.opacity(0.4), radius: radius)
    }
}
