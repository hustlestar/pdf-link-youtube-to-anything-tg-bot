// swift-tools-version: 5.9

import PackageDescription

let package = Package(
    name: "ContentForge",
    platforms: [
        .iOS(.v17),
    ],
    products: [
        .library(
            name: "ContentForge",
            targets: ["ContentForge"]
        ),
    ],
    dependencies: [
        .package(
            url: "https://github.com/gonzalezreal/swift-markdown-ui",
            from: "2.0.0"
        ),
    ],
    targets: [
        .target(
            name: "ContentForge",
            dependencies: [
                .product(name: "MarkdownUI", package: "swift-markdown-ui"),
            ],
            path: "Sources/ContentForge"
        ),
    ]
)
