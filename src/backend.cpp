#include "backend.h"
#include "playerinput.h"
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLockFile>
#include <QProcess>
#include <QProcessEnvironment>
#include <QQuickWindow>
#include <QRandomGenerator>
#include <QSaveFile>
#include <QStandardPaths>
#include <QTemporaryFile>
#include <QUrlQuery>
#include <QCollator>
#include <algorithm>
#include <cmath>

Backend::Backend(const QString &root, const QString &configPath, QObject *parent, const QStringList &integrationCommand)
    : QObject(parent), m_root(root), m_configPath(configPath.isEmpty()
          ? QStandardPaths::writableLocation(QStandardPaths::ConfigLocation) + "/omarchy-after-dark/settings.json" : configPath) {
    m_integrationCommand = integrationCommand.isEmpty() ? QStringList{"python3", root + "/desktop/integration.py"} : integrationCommand;
    m_timeoutDebounce.setSingleShot(true); m_timeoutDebounce.setInterval(400);
    connect(&m_timeoutDebounce, &QTimer::timeout, this, [this] { runIntegration("timeout", m_idleTimeout); });
    QFile catalog(root + "/desktop/catalog.json");
    if (!catalog.open(QIODevice::ReadOnly)) { m_error = tr("The local screensaver collection is missing."); return; }
    for (const auto &entry : QJsonDocument::fromJson(catalog.readAll()).object().value("modules").toArray())
        m_catalog.append(entry.toObject());
    QCollator collator(QLocale::English); collator.setCaseSensitivity(Qt::CaseInsensitive);
    collator.setNumericMode(true);
    std::stable_sort(m_catalog.begin(), m_catalog.end(), [&collator](const auto &a, const auto &b) {
        const int names = collator.compare(a.value("name").toString(), b.value("name").toString());
        return names ? names < 0 : collator.compare(a.value("edition").toString(), b.value("edition").toString()) < 0;
    });
    m_moduleSearch.setModules(m_catalog);
    m_saved = defaults();
    QFile settings(m_configPath);
    if (settings.exists()) {
        QJsonParseError parse;
        if (!settings.open(QIODevice::ReadOnly) || settings.size() > 1024 * 1024) {
            m_error = tr("Cannot read settings: %1").arg(m_configPath); m_loadFailed = true;
        } else {
            const auto doc = QJsonDocument::fromJson(settings.readAll(), &parse);
            if (parse.error != QJsonParseError::NoError || !doc.isObject()) {
                m_error = tr("Invalid settings JSON: %1").arg(m_configPath); m_loadFailed = true;
            } else if (!validate(doc.object(), m_error)) m_loadFailed = true;
            else m_saved = doc.object();
        }
    }
    m_draft = m_saved;
}

QJsonObject Backend::defaults() const {
    return {{"schemaVersion", 1}, {"selected", "toasters"}, {"settings", QJsonObject()},
            {"playback", QJsonObject{{"shuffle", false}, {"allMonitors", true}, {"realScreen", false}, {"interactionKey", "CapsLock"}}},
            {"audio", QJsonObject{{"muted", true}, {"volume", 0.7}}}};
}

QVariantList Backend::modules() const {
    QVariantList result;
    for (const auto &m : m_catalog) result.append(m.toVariantMap());
    return result;
}
QJsonObject Backend::module() const {
    for (const auto &m : m_catalog) if (m.value("id").toString() == selected()) return m;
    return {};
}
QVariantList Backend::fields() const { return module().value("fields").toArray().toVariantList(); }
QString Backend::selected() const { return m_draft.value("selected").toString(); }
QString Backend::moduleName() const { return module().value("name").toString(); }
QString Backend::edition() const { return module().value("edition").toString(); }
bool Backend::shuffle() const { return m_draft.value("playback").toObject().value("shuffle").toBool(); }
bool Backend::allMonitors() const { return m_draft.value("playback").toObject().value("allMonitors").toBool(true); }
bool Backend::realScreen() const { return m_draft.value("playback").toObject().value("realScreen").toBool(false); }
QString Backend::interactionKey() const { return m_draft.value("playback").toObject().value("interactionKey").toString("CapsLock"); }
bool Backend::captureInteractionKey(int key) {
    const auto name = PlayerInput::nameForKey(key);
    if (name.isEmpty()) { m_error = tr("Choose a single key such as F10. Esc and modifier keys are reserved."); emit changed(); return false; }
    auto playback = m_draft.value("playback").toObject(); playback["interactionKey"] = name;
    m_draft["playback"] = playback; if (!m_loadFailed) m_error.clear(); emit changed(); return true;
}
bool Backend::muted() const { return m_draft.value("audio").toObject().value("muted").toBool(true); }
double Backend::volume() const { return m_draft.value("audio").toObject().value("volume").toDouble(0.7); }
QString Backend::soundDirectory() const {
    if (selected() != "star-trek-sounder") return {};
    auto directory = value("sound-directory");
    if (directory.startsWith("~/")) directory = QDir::home().filePath(directory.mid(2));
    return directory;
}
QString Backend::audioStatus() const {
    if (!soundDirectory().isEmpty()) return QFileInfo(soundDirectory()).isDir() ? tr("Audio: WAV folder") : tr("Audio: folder not found");
    const auto mode = module().value("audio").toObject().value("playback").toString();
    if (mode == "music") return tr("Audio: music");
    if (mode == "effects") return tr("Audio: effects");
    if (mode == "partial") return tr("Audio: some effects");
    return tr("Audio: not available yet");
}
void Backend::setMuted(bool value) {
    if (muted() == value) return;
    auto audio = m_draft.value("audio").toObject(); audio["muted"] = value;
    m_draft["audio"] = audio; emit changed();
}
void Backend::setVolume(double value) {
    if (!std::isfinite(value) || value < 0 || value > 1 || qFuzzyCompare(volume(), value)) return;
    auto audio = m_draft.value("audio").toObject(); audio["volume"] = value;
    m_draft["audio"] = audio; emit changed();
}
void Backend::setRealScreen(bool enabled) {
    auto playback = m_draft.value("playback").toObject(); playback["realScreen"] = enabled;
    m_draft["playback"] = playback; emit changed();
}
void Backend::select(const QString &id) {
    for (const auto &m : m_catalog) if (m.value("id").toString() == id) {
        if (selected() != id) { m_draft["selected"] = id; emit changed(); }
        return;
    }
}
void Backend::setShuffle(bool value) {
    auto playback = m_draft.value("playback").toObject(); playback["shuffle"] = value;
    m_draft["playback"] = playback; emit changed();
}
void Backend::setAllMonitors(bool value) {
    auto playback = m_draft.value("playback").toObject(); playback["allMonitors"] = value;
    m_draft["playback"] = playback; emit changed();
}
QString Backend::value(const QString &name) const {
    const auto values = m_draft.value("settings").toObject().value(selected()).toObject();
    if (values.contains(name)) return values.value(name).toString();
    for (const auto &field : fields()) if (field.toMap().value("name").toString() == name)
        return field.toMap().value("default").toString();
    return {};
}
void Backend::setValue(const QString &name, const QString &value) {
    auto settings = m_draft.value("settings").toObject();
    auto values = settings.value(selected()).toObject(); values[name] = value; settings[selected()] = values;
    auto candidate = m_draft; candidate["settings"] = settings;
    QString error;
    if (!validate(candidate, error)) { m_error = error; emit changed(); return; }
    m_draft = candidate; if (!m_loadFailed) m_error.clear(); emit changed();
}
void Backend::resetModule() {
    auto settings = m_draft.value("settings").toObject(); settings.remove(selected());
    m_draft["settings"] = settings; emit changed();
}
void Backend::revert() { m_draft = m_saved; if (!m_loadFailed) m_error.clear(); emit changed(); }

bool Backend::validate(const QJsonObject &config, QString &error) const {
    auto fail = [&](const QString &message) { error = message; return false; };
    if (config.value("schemaVersion") != 1) return fail(tr("Unsupported settings version."));
    QMap<QString, QJsonObject> known;
    for (const auto &m : m_catalog) known.insert(m.value("id").toString(), m);
    if (!known.contains(config.value("selected").toString())) return fail(tr("Unknown screensaver."));
    if (!config.value("settings").isObject()) return fail(tr("Module settings must be an object."));
    const auto settings = config.value("settings").toObject();
    for (auto module = settings.begin(); module != settings.end(); ++module) {
        if (!known.contains(module.key()) || !module.value().isObject()) return fail(tr("Unknown module settings."));
        const auto values = module.value().toObject();
        for (auto option = values.begin(); option != values.end(); ++option) {
            bool valid = false;
            for (const auto &field : known[module.key()].value("fields").toArray()) {
                const auto f = field.toObject();
                if (f.value("name").toString() != option.key() || !option.value().isString()) continue;
                const auto v = option.value().toString();
                valid = f.value("type") == "boolean" ? (v == "yes" || v == "no")
                    : f.value("editable").toBool() ? v.size() <= 1000 : f.value("values").toArray().contains(v);
            }
            if (!valid) return fail(tr("Invalid value for %1 / %2.").arg(module.key(), option.key()));
        }
    }
    if (!config.value("playback").isObject()) return fail(tr("Invalid playback settings."));
    const auto playback = config.value("playback").toObject();
    for (const auto *key : {"shuffle", "allMonitors"})
        if (!playback.value(key).isBool()) return fail(tr("Invalid playback settings."));
    if (playback.contains("realScreen") && !playback.value("realScreen").isBool()) return fail(tr("Invalid screen capture setting."));
    if (playback.contains("interactionKey") && (!playback.value("interactionKey").isString()
        || PlayerInput::keyForName(playback.value("interactionKey").toString()) == Qt::Key_unknown)) return fail(tr("Invalid interaction key."));
    const auto audio = config.value("audio").toObject();
    if (!audio.value("muted").isBool() || !audio.value("volume").isDouble()
        || audio.value("volume").toDouble() < 0 || audio.value("volume").toDouble() > 1)
        return fail(tr("Invalid audio settings."));
    error.clear(); return true;
}
bool Backend::replaceConfig(const QJsonObject &config) {
    if (!validate(config, m_error)) { emit changed(); return false; }
    m_draft = config; emit changed(); return true;
}
bool Backend::save() {
    if (m_loadFailed) { emit changed(); return false; }
    if (!validate(m_draft, m_error)) { emit changed(); return false; }
    if (!QDir().mkpath(QFileInfo(m_configPath).absolutePath())) {
        m_error = tr("Cannot create the settings directory."); emit changed(); return false;
    }
    QLockFile lock(m_configPath + ".lock");
    if (!lock.tryLock(500)) { m_error = tr("Another window is saving settings. Try again."); emit changed(); return false; }
    QFile current(m_configPath);
    if (current.exists() && (!current.open(QIODevice::ReadOnly)
        || current.size() > 1024 * 1024 || QJsonDocument::fromJson(current.readAll()).object() != m_saved)) {
        m_error = tr("Settings changed in another window. Reopen settings before applying this draft."); emit changed(); return false;
    }
    QSaveFile file(m_configPath);
    const auto bytes = QJsonDocument(m_draft).toJson();
    if (!file.open(QIODevice::WriteOnly) || file.write(bytes) != bytes.size() || !file.commit()) {
        m_error = tr("Cannot save settings: %1").arg(file.errorString()); emit changed(); return false;
    }
    m_saved = m_draft; m_error.clear(); emit changed(); return true;
}
QUrl Backend::previewUrl() const {
    QUrl url("afterdark://bundle/" + module().value("file").toString()); QUrlQuery query;
    for (const auto &field : fields()) {
        const auto name = field.toMap().value("name").toString(); query.addQueryItem(name, value(name));
    }
    url.setQuery(query); return url;
}
QString Backend::hostScript() const {
    QFile script(":/audio.js");
    if (!script.open(QIODevice::ReadOnly)) return {};
    auto audio = m_draft.value("audio").toObject(); audio["enabled"] = m_audioOwner;
    QString desktop;
    if (m_desktopFrame) { QFile file(":/desktop.js"); if (file.open(QIODevice::ReadOnly)) desktop = QString::fromUtf8(file.readAll()); }
    QFile bridge(":/interaction.js"); QString interaction;
    if (bridge.open(QIODevice::ReadOnly)) interaction = QString::fromUtf8(bridge.readAll())
        + "\nAfterDarkInteraction.configure(" + QString::fromUtf8(QJsonDocument(QJsonObject{
            {"enabled", m_interactionHost && interactiveSupported()}, {"kind", module().value("interaction")}, {"keyName", interactionKey()}}).toJson(QJsonDocument::Compact)) + ");\n";
    auto audioManifest = module().value("audio").toObject();
    if (!soundDirectory().isEmpty()) {
        QJsonObject cues;
        const auto files = QDir(soundDirectory()).entryInfoList(QDir::Files | QDir::NoSymLinks, QDir::Name);
        int index = 0;
        for (const auto &file : files) {
            if (index >= 1000) break;
            if (file.suffix().compare("wav",Qt::CaseInsensitive) || file.size() > 64*1024*1024) continue;
            cues.insert("user-" + QString::number(index++), QJsonObject{
                {"src", "afterdark://bundle/user-audio/" + QString::fromUtf8(QUrl::toPercentEncoding(file.fileName()))}, {"name",file.fileName()}});
        }
        audioManifest["cues"] = cues;
    }
    return desktop + '\n' + interaction + QString::fromUtf8(script.readAll()) + "\nAfterDarkAudio.configure("
        + QString::fromUtf8(QJsonDocument(audio).toJson(QJsonDocument::Compact)) + ");\nAfterDarkAudio.register("
        + QString::fromUtf8(QJsonDocument(audioManifest).toJson(QJsonDocument::Compact)) + ");";
}
void Backend::randomModule() {
    // CSS variants remain selectable, while shuffle uses the decoded original collection.
    QStringList choices;
    for (const auto &m : m_catalog) if (m.value("kind") != "css") choices.append(m.value("id").toString());
    if (!choices.isEmpty()) select(choices.at(QRandomGenerator::global()->bounded(choices.size())));
}
void Backend::preview() {
    if (m_previewRunning) return;
    auto file = new QTemporaryFile(QDir::tempPath() + "/omarchy-after-dark-XXXXXX.json", this);
    if (!file->open()) { m_error = file->errorString(); delete file; emit changed(); return; }
    file->write(QJsonDocument(m_draft).toJson()); file->flush();
    auto process = new QProcess(this);
    connect(process, &QProcess::finished, this, [this, process, file](int code) {
        if (code) { m_error = QString::fromUtf8(process->readAllStandardError()).trimmed(); emit changed(); }
        m_previewRunning = false; emit previewFinished(); process->deleteLater(); file->deleteLater();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process, file] {
        m_error = process->errorString(); m_previewRunning = false; emit previewFinished();
        emit changed(); process->deleteLater(); file->deleteLater();
    });
    auto env = QProcessEnvironment::systemEnvironment(); env.insert("OMARCHY_AFTER_DARK_BINARY", QCoreApplication::applicationFilePath());
    process->setProcessEnvironment(env); m_previewRunning = true; emit previewStarting();
    QTimer::singleShot(200, process, [this, process, file] {
        process->start("python3", {m_root + "/desktop/launch.py", "--preview", "--config", file->fileName(), "--assets", m_root});
    });
}
void Backend::integration(const QString &action) {
    if (action != "enable" && action != "disable" && action != "lock-enable" && action != "lock-disable") return;
    if (action == "enable" && dirty() && !save()) return;
    runIntegration(action);
}
void Backend::refreshIntegration() { if (!m_integrationRunning) runIntegration("status"); }
void Backend::setIdleTimeout(int seconds) {
    if (seconds < 0 || seconds > 86400 || seconds == m_idleTimeout) return;
    m_idleTimeout = seconds; emit integrationChanged(); m_timeoutDebounce.start();
}
void Backend::runIntegration(const QString &action, int seconds) {
    if (m_integrationRunning) { m_pendingAction = action; m_pendingSeconds = seconds; return; }
    m_integrationRunning = true;
    m_integrationBusy = action != "status"; emit integrationChanged();
    if (action != "status") m_notice.clear();
    auto process = new QProcess(this);
    connect(process, &QProcess::finished, this, [this, process, action](int code) {
        const auto previousError = m_error;
        const auto result = QJsonDocument::fromJson(process->readAllStandardOutput()).object();
        if (!code && result.value("ok").toBool()) {
            m_idleOverride = result.value("enabled").toBool(); m_integrationKnown = true;
            m_lockOverride = result.value("lockEnabled").toBool();
            if (!m_timeoutDebounce.isActive() && m_pendingAction != "timeout") m_idleTimeout = result.value("timeout").toInt(150);
            if (action != "status") m_error.clear();
        } else {
            m_error = QString::fromUtf8(process->readAllStandardError()).trimmed();
            if (m_error.isEmpty()) m_error = tr("Cannot read Omarchy's idle settings.");
        }
        m_integrationRunning = false; m_integrationBusy = false;
        emit integrationChanged();
        if (action != "status" || previousError != m_error) emit changed();
        process->deleteLater();
        if (!m_pendingAction.isEmpty()) {
            const auto next = m_pendingAction; const auto seconds = m_pendingSeconds;
            m_pendingAction.clear(); runIntegration(next, seconds);
        }
    });
    connect(process, &QProcess::errorOccurred, this, [this, process] {
        m_error = process->errorString(); m_integrationRunning = false; m_integrationBusy = false;
        emit integrationChanged(); emit changed(); process->deleteLater();
    });
    auto args = m_integrationCommand.mid(1); args.append(action);
    if (seconds >= 0) args.append({"--seconds", QString::number(seconds)});
    process->start(m_integrationCommand.first(), args);
}
void Backend::screenshot(const QString &path) {
    for (auto window : QGuiApplication::allWindows()) if (auto quick = qobject_cast<QQuickWindow *>(window)) {
        if (quick->isVisible() && !quick->grabWindow().save(path)) m_error = tr("Cannot save screenshot.");
    }
}
