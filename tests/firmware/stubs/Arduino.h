#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
#include <time.h>
#include <string>
#include <algorithm>
using std::min; using std::max;
#define ESP_ARDUINO_VERSION_MAJOR 3
#define OUTPUT 1
#define INPUT 0
#define INPUT_PULLUP 2
#define LOW 0
#define HIGH 1
#define ADC_11db 3
#define PROGMEM
#include <sys/time.h>
#define ARDUINOJSON_ENABLE_ARDUINO_STRING 0
void configTzTime(const char*,const char*,const char* =nullptr,const char* =nullptr);
void delayMicroseconds(uint32_t);
class String {
 public: std::string s;
  String() {} String(const char* c):s(c?c:"") {} String(const std::string& x):s(x){}
  String(float f,int d){char b[32];snprintf(b,32,"%.*f",d,f);s=b;} String(int i){s=std::to_string(i);}
  const char* c_str() const {return s.c_str();} size_t length() const {return s.size();}
  String operator+(const String&o) const {return String(s+o.s);} String& operator+=(const String&o){s+=o.s;return *this;}
  friend String operator+(const char*a,const String&b){return String(std::string(a)+b.s);}
  bool operator==(const char*o) const {return s==o;}
  int toInt() const {return atoi(s.c_str());} void reserve(size_t n){s.reserve(n);} 
  size_t write(uint8_t c){s+=(char)c;return 1;} size_t write(const uint8_t*b,size_t n){s.append((const char*)b,n);return n;}
};
struct SerialT { std::string in; void println(){puts("");} void begin(long){} template<class...A> void printf(const char*f,A...a){::printf(f,a...);} void println(const char*s){puts(s);} void println(const String&s){puts(s.c_str());} void print(const char*s){fputs(s,stdout);} int available(){return (int)in.size();} int read(){ if(in.empty()) return -1; int c=in[0]; in.erase(0,1); return c;} void print(char c){putchar(c);} };
extern SerialT Serial;
uint32_t millis(); uint32_t micros(); void delay(uint32_t);
#ifndef IRAM_ATTR
#define IRAM_ATTR
#endif
#ifndef FALLING
#define FALLING 2
#endif
inline int digitalPinToInterrupt(int p){return p;}
inline void attachInterrupt(int, void(*)(), int){}
inline void noInterrupts(){} inline void interrupts(){}
void pinMode(uint8_t,uint8_t); void digitalWrite(uint8_t,uint8_t); int digitalRead(uint8_t);
uint32_t analogReadMilliVolts(uint8_t); void analogSetPinAttenuation(uint8_t,int);
bool ledcAttach(uint8_t,uint32_t,uint8_t); bool ledcWrite(uint8_t,uint32_t);
long random(long,long); void randomSeed(unsigned long);
template<class T> T constrain(T v,T a,T b){return v<a?a:v>b?b:v;}
