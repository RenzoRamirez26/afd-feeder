#pragma once
#include <Arduino.h>
#include <functional>
enum HTTPMethod{HTTP_GET,HTTP_POST,HTTP_PUT,HTTP_DELETE,HTTP_OPTIONS,HTTP_ANY};
enum HTTPAuthMethod{BASIC_AUTH,DIGEST_AUTH};
#define CONTENT_LENGTH_UNKNOWN ((size_t)-1)
struct WiFiClient{size_t write(const char*,size_t n){return n;}};
struct WebServer{ WebServer(int){} void on(const char*,HTTPMethod,std::function<void()>){} void on(const char*,std::function<void()>){} void onNotFound(std::function<void()>){} void begin(){} void handleClient(){}
 bool authenticate(const char*,const char*){return true;} void requestAuthentication(HTTPAuthMethod,const char* =nullptr){}
 void sendHeader(const char*,const char*,bool=false){} void send(int,const char* ="",const String& ="" ){} void send(int,const char*,const char*){} void send_P(int,const char*,const char*){}
 void setContentLength(size_t){} void sendContent(const String&){} void sendContent(const char*){} void sendContent(const char*,size_t){}
 std::string arg(const char*){return "";} bool hasArg(const char*){return false;} String uri(){return "";} int method(){return 0;} WiFiClient client(){return {};} };
