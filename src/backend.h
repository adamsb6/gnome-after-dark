#pragma once
#include <QObject>
#include <QJsonObject>
#include <QUrl>
#include <QVariantList>
#include <QTimer>
#include <QStringList>
#include "modulesearch.h"

class Backend : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantList modules READ modules CONSTANT)
    Q_PROPERTY(ModuleSearch *moduleSearch READ moduleSearch CONSTANT)
    Q_PROPERTY(QVariantList fields READ fields NOTIFY changed)
    Q_PROPERTY(QString selected READ selected WRITE select NOTIFY changed)
    Q_PROPERTY(QString moduleName READ moduleName NOTIFY changed)
    Q_PROPERTY(QString edition READ edition NOTIFY changed)
    Q_PROPERTY(QUrl previewUrl READ previewUrl NOTIFY changed)
    Q_PROPERTY(bool dirty READ dirty NOTIFY changed)
    Q_PROPERTY(QString error READ error NOTIFY changed)
    Q_PROPERTY(bool shuffle READ shuffle WRITE setShuffle NOTIFY changed)
    Q_PROPERTY(bool allMonitors READ allMonitors WRITE setAllMonitors NOTIFY changed)
    Q_PROPERTY(QString hostScript READ hostScript NOTIFY changed)
    Q_PROPERTY(QString notice READ notice NOTIFY changed)
    Q_PROPERTY(bool integrationBusy READ integrationBusy NOTIFY integrationChanged)
    Q_PROPERTY(bool idleOverride READ idleOverride NOTIFY integrationChanged)
    Q_PROPERTY(bool lockOverride READ lockOverride NOTIFY integrationChanged)
    Q_PROPERTY(bool integrationKnown READ integrationKnown NOTIFY integrationChanged)
    Q_PROPERTY(int idleTimeout READ idleTimeout WRITE setIdleTimeout NOTIFY integrationChanged)
    Q_PROPERTY(bool realScreen READ realScreen WRITE setRealScreen NOTIFY changed)
    Q_PROPERTY(bool muted READ muted WRITE setMuted NOTIFY changed)
    Q_PROPERTY(double volume READ volume WRITE setVolume NOTIFY changed)
    Q_PROPERTY(QString audioStatus READ audioStatus NOTIFY changed)
    Q_PROPERTY(QString interactionKey READ interactionKey NOTIFY changed)
    Q_PROPERTY(bool interactiveSupported READ interactiveSupported NOTIFY changed)
public:
    Backend(const QString &root, const QString &configPath = {}, QObject *parent = nullptr, const QStringList &integrationCommand = {});
    QVariantList modules() const;
    ModuleSearch *moduleSearch() { return &m_moduleSearch; }
    QVariantList fields() const;
    QString selected() const;
    QString moduleName() const;
    QString edition() const;
    QUrl previewUrl() const;
    bool dirty() const { return m_draft != m_saved; }
    QString error() const { return m_error; }
    bool shuffle() const;
    bool allMonitors() const;
    QString hostScript() const;
    QString notice() const { return m_notice; }
    bool integrationBusy() const { return m_integrationBusy; }
    bool idleOverride() const { return m_idleOverride; }
    bool lockOverride() const { return m_lockOverride; }
    bool integrationKnown() const { return m_integrationKnown; }
    int idleTimeout() const { return m_idleTimeout; }
    void setIdleTimeout(int seconds);
    bool realScreen() const;
    bool muted() const;
    double volume() const;
    QString audioStatus() const;
    QString interactionKey() const;
    bool interactiveSupported() const { return !module().value("interaction").toString().isEmpty(); }
    QString soundDirectory() const;
    void setInteractionHost(bool value) { m_interactionHost = value; }
    Q_INVOKABLE bool captureInteractionKey(int key);
    void setMuted(bool value);
    void setVolume(double value);
    bool usesDesktop() const { return module().value("usesDesktop").toBool(); }
    void setDesktopFrameAvailable(bool value) { m_desktopFrame = value; }
    void setRealScreen(bool enabled);
    QJsonObject config() const { return m_draft; }
    bool valid() const { return !m_catalog.isEmpty() && m_error.isEmpty(); }
    bool validate(const QJsonObject &config, QString &error) const;
    bool replaceConfig(const QJsonObject &config);
    void setAudioOwner(bool value) { m_audioOwner = value; }
    void select(const QString &id);
    void setShuffle(bool value);
    void setAllMonitors(bool value);
    Q_INVOKABLE QString value(const QString &name) const;
    Q_INVOKABLE void setValue(const QString &name, const QString &value);
    Q_INVOKABLE void resetModule();
    Q_INVOKABLE void revert();
    Q_INVOKABLE bool save();
    Q_INVOKABLE void preview();
    Q_INVOKABLE void integration(const QString &action);
    Q_INVOKABLE void refreshIntegration();
    Q_INVOKABLE void randomModule();
    Q_INVOKABLE void screenshot(const QString &path);
signals:
    void changed();
    void integrationChanged();
    void previewStarting();
    void previewFinished();
private:
    ModuleSearch m_moduleSearch;
    QJsonObject module() const;
    QJsonObject defaults() const;
    void runIntegration(const QString &action, int seconds = -1);
    QString m_root, m_configPath, m_error;
    QList<QJsonObject> m_catalog;
    QJsonObject m_saved, m_draft;
    bool m_audioOwner = false;
    bool m_interactionHost = false;
    bool m_loadFailed = false;
    bool m_integrationBusy = false;
    QString m_notice;
    bool m_integrationRunning = false, m_idleOverride = false, m_lockOverride = false, m_integrationKnown = false;
    int m_idleTimeout = 150, m_pendingSeconds = -1;
    QString m_pendingAction;
    QStringList m_integrationCommand;
    QTimer m_timeoutDebounce;
    bool m_desktopFrame = false, m_previewRunning = false;
};
