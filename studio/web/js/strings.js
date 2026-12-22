// 분석 공간의 영어 문구 — 다른 모듈의 t() 가 불리기 전에 넣는다 (main.js 가 맨 먼저 import 한다)
import { addStrings } from '/static/js/i18n.js';
import en from '../lang/en.js';

addStrings(en);
