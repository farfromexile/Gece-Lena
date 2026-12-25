import 'package:shared_preferences/shared_preferences.dart';

import '../models/wear_models.dart';

/// Wear OS ayarlarını `shared_preferences` içinde kalıcı saklar.
class SettingsStore {
  static const String _keyBaseUrl = 'gece_lena_base_url';
  static const String _keyToken = 'gece_lena_api_token';
  static const String _keyAutoSend = 'gece_lena_auto_send_hr';
  static const String _keyUserName = 'gece_lena_user_name';
  static const String _keyLightOn = 'gece_lena_light_on';

  Future<WearSettings> load() async {
    final prefs = await SharedPreferences.getInstance();
    final rawName = prefs.getString(_keyUserName) ?? 'Nihat';
    final safeName = WearSettings.allowedUserNames.contains(rawName)
        ? rawName
        : 'Nihat';

    final storedUrl = prefs.getString(_keyBaseUrl);
    final storedToken = prefs.getString(_keyToken);

    return WearSettings(
      baseUrl: (storedUrl == null || storedUrl.trim().isEmpty)
          ? WearSettings.defaultBaseUrl
          : storedUrl,
      token: (storedToken == null || storedToken.trim().isEmpty)
          ? WearSettings.defaultToken
          : storedToken,
      autoSendHeartRate: prefs.getBool(_keyAutoSend) ?? true,
      userName: safeName,
      lightOn: prefs.getBool(_keyLightOn) ?? false,
    );
  }

  Future<void> save(WearSettings settings) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_keyBaseUrl, settings.normalizedBaseUrl);
    await prefs.setString(_keyToken, settings.token.trim());
    await prefs.setBool(_keyAutoSend, settings.autoSendHeartRate);
    await prefs.setString(_keyUserName, settings.userName);
    await prefs.setBool(_keyLightOn, settings.lightOn);
  }

  Future<void> saveLightState(bool isOn) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_keyLightOn, isOn);
  }
}
