#pragma once
#include <Arduino.h>
struct IPAddress{String toString(){return "";}};
#define WIFI_STA 1
#define WIFI_AP 2
#define WL_CONNECTED 3
struct WiFiT{ void mode(int){} void begin(const char*,const char*){} int status(){return 0;} IPAddress localIP(){return {};} IPAddress softAPIP(){return {};} bool softAP(const char*,const char* =nullptr){return true;} void setHostname(const char*){} void disconnect(bool=false){} };
extern WiFiT WiFi;
