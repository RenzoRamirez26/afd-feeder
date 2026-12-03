#include <cmath>
#pragma once
#include <Arduino.h>
struct Preferences{ float f_=NAN; uint32_t u_=0; bool hasF=false;
  float getFloat(const char*,float d=0){return hasF?f_:d;} void putFloat(const char*,float v){f_=v;hasF=true;}
  uint32_t getULong(const char*,uint32_t d=0){return u_?u_:d;} void putULong(const char*,uint32_t v){u_=v;}
 bool begin(const char*,bool=false){return true;} void end(){} uint8_t getUChar(const char*,uint8_t d=0){return d;} bool getBool(const char*,bool d=false){return d;} void putUChar(const char*,uint8_t){} void putBool(const char*,bool){} int getInt(const char*,int d=0){return d;} void putInt(const char*,int){} void clear(){} uint32_t getUInt(const char*,uint32_t d=0){return d;} void putUInt(const char*,uint32_t){} String getString(const char*,const String& d=String()){return d;} void putString(const char*,const String&){} bool isKey(const char*){return false;}};
