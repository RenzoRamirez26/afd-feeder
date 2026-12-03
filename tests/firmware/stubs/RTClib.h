#pragma once
#include <Arduino.h>
struct DateTime { DateTime(int,int,int,int,int,int){} int year(){return 2026;} int month(){return 1;} int day(){return 1;} int hour(){return 0;} int minute(){return 0;} int second(){return 0;} };
struct RTC_DS3231 { bool begin(){return true;} bool lostPower(){return false;} DateTime now(){return DateTime(0,0,0,0,0,0);} void adjust(const DateTime&){} };
