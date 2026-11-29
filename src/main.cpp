#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QQuickWebEngineProfile>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>
#include <QWebEngineUrlRequestInterceptor>
#include <QWebEngineUrlRequestInfo>
#include <QLocalServer>
#include <QLocalSocket>
#include <QMouseEvent>
#include <QElapsedTimer>
#include <QFile>
#include <QDir>
#include <QJsonDocument>
#include <QJsonArray>
#include <QProcess>
#include <QProcessEnvironment>
#include <QSaveFile>
#include <memory>
#include <cmath>
#include <functional>
#include <QBuffer>
#include <QImage>
#include <QImageWriter>
#include <QSocketNotifier>
#include <unistd.h>
#include <QStandardPaths>
#include <QTimer>
#include <QTextStream>
#include "backend.h"
#include "playerinput.h"
#include "content.h"
#include "theme.h"
#include "translator.h"

class OfflineOnly : public QWebEngineUrlRequestInterceptor {
public:
    void interceptRequest(QWebEngineUrlRequestInfo &info) override {
        const auto scheme = info.requestUrl().scheme();
        if (scheme != "afterdark" && scheme != "data" && scheme != "blob" && scheme != "qrc" && scheme != "about")
            info.block(true);
    }
};

// Each output is a separate Wayland client, placed by the launcher. A local
// session-scoped connection makes activity on any output dismiss all outputs.
class Dismissal : public QObject {
public:
    ~Dismissal() override {
        m_dismissing = true;
        for (auto peer : m_peers) QObject::disconnect(peer, nullptr, this, nullptr);
    }
    Dismissal(bool preview, QObject *parent) : QObject(parent) {
        if (!preview) {
            const auto name = QStandardPaths::writableLocation(QStandardPaths::RuntimeLocation)
                + "/omarchy-after-dark-" + QString::number(qHash(qgetenv("WAYLAND_DISPLAY"))) + "-v2.sock";
            m_peer.connectToServer(name);
            if (m_peer.waitForConnected(200)) {
                connect(&m_peer, &QLocalSocket::readyRead, this, [this] { receive(&m_peer, false); });
                connect(&m_peer, &QLocalSocket::disconnected, qApp, &QCoreApplication::quit);
            } else {
                m_peer.abort(); QLocalServer::removeServer(name);
                m_server.setSocketOptions(QLocalServer::UserAccessOption);
                if (!m_server.listen(name)) qFatal("Cannot establish the screensaver dismissal channel");
                connect(&m_server, &QLocalServer::newConnection, this, [this] {
                    while (m_server.hasPendingConnections()) {
                        auto peer = m_server.nextPendingConnection(); m_peers.append(peer);
                        connect(peer, &QLocalSocket::readyRead, this, [this, peer] { receive(peer, true); });
                        peer->write(m_interactive ? "interactive:1\n" : "interactive:0\n");
                        connect(peer, &QLocalSocket::disconnected, this, [this] { dismiss(); });
                    }
                });
            }
        }
    }
    std::function<void(bool)> onInteractive;
    void setInteractive(bool active) {
        m_interactive = active;
        const QByteArray line = active ? "interactive:1\n" : "interactive:0\n";
        if (m_peer.state() == QLocalSocket::ConnectedState) { m_peer.write(line); m_peer.flush(); }
        for (auto peer : m_peers) { peer->write(line); peer->flush(); }
    }
    void receive(QLocalSocket *socket, bool server) {
        while (socket->canReadLine()) {
            const auto line = socket->readLine(64).trimmed();
            if (line == "interactive:1" || line == "interactive:0") {
                m_interactive = line == "interactive:1";
                if (onInteractive) onInteractive(m_interactive);
                if (server) for (auto peer : m_peers) { peer->write(line + '\n'); peer->flush(); }
            } else { dismiss(); return; }
        }
    }
    void dismiss() {
        if (m_dismissing) return;
        m_dismissing = true;
        if (m_peer.state() == QLocalSocket::ConnectedState) { m_peer.write("dismiss\n"); m_peer.flush(); }
        for (auto peer : m_peers) { peer->write("dismiss\n"); peer->flush(); }
        QCoreApplication::quit();
    }
private:
    QLocalServer m_server;
    QLocalSocket m_peer;
    QList<QLocalSocket *> m_peers;
    bool m_dismissing = false, m_interactive = false;
};

int main(int argc, char **argv) {
    QStringList args;
    for (int i = 1; i < argc; ++i) args.append(QString::fromLocal8Bit(argv[i]));
    auto argument = [&](const QString &name) {
        const int i = args.indexOf(name); return i >= 0 && i + 1 < args.size() ? args.at(i + 1) : QString();
    };
    const QString command = args.isEmpty() ? "open" : args.first();
    const bool renderLock = command == "render-lock";
    const bool graphical = command == "open" || command == "run" || renderLock;
    if (renderLock) {
        // Match the lock surface's logical coordinates and physical pixel density.
        // Setting this before QGuiApplication also gives Chromium the correct DPR.
        bool validScale = false;
        const double scale = argument("--scale").toDouble(&validScale);
        qputenv("QT_SCALE_FACTOR", QByteArray::number(validScale && std::isfinite(scale) ? qBound(0.25, scale, 4.0) : 1.0));
        qputenv("QT_QPA_PLATFORM", "offscreen"); qputenv("QT_QPA_PLATFORMTHEME", "generic");
        qputenv("QT_QUICK_BACKEND", "software");
        qputenv("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu");
    }
    if (!graphical) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
        qputenv("QT_QPA_PLATFORMTHEME", "generic");
    }
    Content::registerScheme();
    if (graphical) QtWebEngineQuick::initialize();
    QGuiApplication app(argc, argv);
    app.setApplicationName("omarchy-after-dark");
    app.setApplicationVersion("0.4.1");
    const bool run = command == "run" || renderLock, preview = args.contains("--preview");
    app.setDesktopFileName(run && !preview ? "org.omarchy.screensaver" : "omarchy-after-dark");
    QQuickStyle::setStyle("Material");
    QString root = argument("--assets");
    if (root.isEmpty()) root = qEnvironmentVariable("OMARCHY_AFTER_DARK_ASSETS");
    if (root.isEmpty()) {
        const auto source = QDir(QCoreApplication::applicationDirPath()).absoluteFilePath("..");
        root = QFile::exists(source + "/desktop/catalog.json") ? source : "/usr/share/omarchy-after-dark";
    }
    Backend backend(root, argument("--config"));
    QTextStream out(stdout), err(stderr);
    if (command == "--help" || command == "help") {
        out << "omarchy-after-dark [open|launch|run|list|settings|check|set|integration|skill]\n"
               "  open                     Configure modules and preview settings\n"
               "  launch [--force]         Start on the configured Hyprland outputs\n"
               "  list --json              List modules, original controls and defaults\n"
               "  settings --json          Read persistent settings\n"
               "  set --json               Validate and atomically save JSON from stdin\n"
               "  check --json             Validate the local collection and configuration\n"
               "  integration enable|disable|status  Manage the user-owned idle integration\n"
               "  skill install            Install agent instructions\n"
               "Options: --assets DIR --config FILE; run: --module ID --preview\n";
        return 0;
    }
    if (command == "launch" || command == "integration") {
        QStringList cli{root + (command == "launch" ? "/desktop/launch.py" : "/desktop/integration.py")};
        cli.append(args.mid(1));
        auto env = QProcessEnvironment::systemEnvironment();
        env.insert("OMARCHY_AFTER_DARK_BINARY", QCoreApplication::applicationFilePath());
        env.insert("OMARCHY_AFTER_DARK_ASSETS", root);
        QProcess process; process.setProcessEnvironment(env); process.setProcessChannelMode(QProcess::ForwardedChannels);
        process.start("python3", cli); if (!process.waitForStarted()) { err << process.errorString() << '\n'; return 1; }
        process.waitForFinished(-1); return process.exitCode();
    }
    if (command == "skill" && args.value(1) == "install") {
        const auto target = QDir::homePath() + "/.codex/skills/omarchy-after-dark";
        QDir().mkpath(target); QSaveFile file(target + "/SKILL.md"); QFile source(root + "/desktop/AGENT-SKILL.md");
        if (!source.open(QIODevice::ReadOnly) || !file.open(QIODevice::WriteOnly)) return 1;
        const auto bytes = source.readAll(); return file.write(bytes) == bytes.size() && file.commit() ? 0 : 1;
    }
    if (!backend.valid() && command != "open") { err << backend.error() << '\n'; return 1; }
    if (command == "list") {
        out << QJsonDocument(QJsonArray::fromVariantList(backend.modules())).toJson(); return 0;
    }
    if (command == "settings") { out << QJsonDocument(backend.config()).toJson(); return 0; }
    if (command == "select") {
        backend.select(args.value(1));
        if (backend.selected() != args.value(1) || !backend.save()) { err << "Cannot select screensaver: " << backend.error() << '\n'; return 1; }
        out << "{\"ok\":true}\n"; return 0;
    }
    if (command == "set") {
        QFile input;
        if (!input.open(stdin, QIODevice::ReadOnly)) { err << "Cannot read stdin\n"; return 1; }
        const auto bytes = input.read(1024 * 1024 + 1);
        if (bytes.size() > 1024 * 1024) { err << "Settings exceed the 1 MiB limit\n"; return 1; }
        QJsonParseError parse; const auto doc = QJsonDocument::fromJson(bytes, &parse);
        if (parse.error != QJsonParseError::NoError || !doc.isObject()) { err << "Invalid settings JSON\n"; return 1; }
        if (!backend.replaceConfig(doc.object()) || !backend.save()) { err << backend.error() << '\n'; return 1; }
        out << "{\"ok\":true}\n"; return 0;
    }
    if (command == "check") {
        for (const auto &module : backend.modules()) {
            if (Content::resolvePath(root, module.toMap().value("file").toString()).isEmpty()) {
                err << "Missing module page\n"; return 1;
            }
        }
        out << "{\"ok\":true,\"modules\":" << backend.modules().size() << "}\n"; return 0;
    }
    if (!graphical) { err << "Unknown command. Use --help.\n"; return 1; }
    if (run) {
        if (!argument("--module").isEmpty()) {
            backend.select(argument("--module"));
            if (backend.selected() != argument("--module")) { err << "Unknown screensaver\n"; return 1; }
        }
        else if (backend.shuffle() && !preview) backend.randomModule();
        backend.setAudioOwner(args.contains("--audio-owner"));
    }
    backend.setInteractionHost(run && !renderLock);
    PlayerInput input(backend.interactionKey(), backend.interactiveSupported(), run && !renderLock);
    auto profile = QQuickWebEngineProfile::defaultProfile();
    profile->setOffTheRecord(true);
    profile->setHttpCacheType(QQuickWebEngineProfile::MemoryHttpCache);
    profile->setPersistentCookiesPolicy(QQuickWebEngineProfile::NoPersistentCookies);
    Content content(root); OfflineOnly offline;
    content.setAudioDirectory(backend.soundDirectory());
    QObject::connect(&backend, &Backend::changed, &content, [&] { content.setAudioDirectory(backend.soundDirectory()); });
    if (run && !argument("--desktop-socket").isEmpty()) {
        QString error;
        const auto frame = Content::receiveDesktop(argument("--desktop-socket"), argument("--desktop-token"), error);
        if (frame.isEmpty()) { err << error << '\n'; return 1; }
        content.setDesktopFrame(frame); backend.setDesktopFrameAvailable(true);
    }
    profile->installUrlSchemeHandler("afterdark", &content);
    profile->setUrlRequestInterceptor(&offline);
    Theme theme; Translator translator; app.installTranslator(&translator);
    QQmlApplicationEngine engine;
    QObject::connect(&translator, &Translator::changed, &engine, &QQmlEngine::retranslate);
    engine.rootContext()->setContextProperty("backend", &backend);
    engine.rootContext()->setContextProperty("playerInput", &input);
    engine.rootContext()->setContextProperty("theme", &theme);
    engine.rootContext()->setContextProperty("translator", &translator);
    const int requestedWidth = qBound(320, argument("--width").toInt(), 7680);
    const int requestedHeight = qBound(200, argument("--height").toInt(), 4320);
    engine.rootContext()->setContextProperty("renderWidth", requestedWidth);
    engine.rootContext()->setContextProperty("renderHeight", requestedHeight);
    engine.load(QUrl(renderLock ? "qrc:/Render.qml" : run ? "qrc:/Player.qml" : "qrc:/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
    std::unique_ptr<Dismissal> dismissal;
    if (run && !renderLock) {
        app.setOverrideCursor(Qt::BlankCursor);
        dismissal = std::make_unique<Dismissal>(preview, &app);
        dismissal->onInteractive = [&input](bool active) { input.setActiveFromSession(active); };
        QObject::connect(&input, &PlayerInput::activationRequested, &app, [&dismissal](bool active) { dismissal->setInteractive(active); });
        QObject::connect(&input, &PlayerInput::dismissRequested, &app, [&dismissal] { dismissal->dismiss(); });
        QObject::connect(&input, &PlayerInput::activeChanged, &app, [&input] {
            if (input.active()) QGuiApplication::restoreOverrideCursor();
            else QGuiApplication::setOverrideCursor(Qt::BlankCursor);
        });
    }
    QTimer frameTimer; QFile frameOutput;
    std::unique_ptr<QSocketNotifier> frameRequests;
    if (renderLock) {
        if (!frameOutput.open(stdout, QIODevice::WriteOnly)) return 1;
        const bool requestedFrames = args.contains("--frame-requests");
        // Omarchy keeps its lock service alive across package/plugin updates.
        // Older overlays have neither flag and still require JPEG until reload.
        const bool losslessFrames = requestedFrames || args.contains("--scale");
        frameTimer.setInterval(losslessFrames ? 33 : 83);
        frameTimer.setTimerType(Qt::PreciseTimer);
        frameTimer.setSingleShot(requestedFrames);
        QObject::connect(&frameTimer, &QTimer::timeout, &app, [&, losslessFrames] {
            auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
            if (!window) return;
            QByteArray bytes; QBuffer buffer(&bytes); buffer.open(QIODevice::WriteOnly);
            QImageWriter writer(&buffer, losslessFrames ? "PNG" : "JPEG");
            // Qt uses a 0–100 compression range. A low nonzero zlib level
            // compresses sparse stars well without spending time on level 9.
            if (losslessFrames) writer.setCompression(20);
            else writer.setQuality(82);
            if (writer.write(window->grabWindow())) {
                frameOutput.write((losslessFrames ? "data:image/png;base64," : "data:image/jpeg;base64,") + bytes.toBase64() + '\n'); frameOutput.flush();
            }
        });
        if (requestedFrames) {
            // Only one frame can be in flight. A slow decoder never builds up a
            // queue of stale frames or blocks the renderer behind its stdout pipe.
            frameRequests = std::make_unique<QSocketNotifier>(STDIN_FILENO, QSocketNotifier::Read, &app);
            QObject::connect(frameRequests.get(), &QSocketNotifier::activated, &app, [&] {
                char request[256];
                const auto length = ::read(STDIN_FILENO, request, sizeof(request));
                if (length <= 0) { frameRequests->setEnabled(false); return; }
                if (QByteArray(request, length).contains('\n') && !frameTimer.isActive()) frameTimer.start(0);
            });
        } else frameTimer.start();
    }
    if (!argument("--screenshot").isEmpty()) {
        const QString path = argument("--screenshot");
        QTimer::singleShot(4000, &app, [&backend, path] { backend.screenshot(path); QCoreApplication::quit(); });
    }
    if (!argument("--quit-after").isEmpty()) QTimer::singleShot(argument("--quit-after").toInt(), &app, &QCoreApplication::quit);
    return app.exec();
}
