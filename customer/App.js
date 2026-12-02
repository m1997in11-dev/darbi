import React,{useRef} from 'react';
import {StatusBar} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import {WebView} from 'react-native-webview';
import HTML from './src/bundle';
export default function App(){
 const web=useRef(null);
 const local=process.env.EXPO_PUBLIC_DARBI_LOCAL_SERVER==='1';
 const send=(id,payload)=>web.current?.injectJavaScript(`window.nativeResult(${JSON.stringify(id)},${JSON.stringify(payload)});true;`);
 async function onMessage(event){
  let m;try{m=JSON.parse(event.nativeEvent.data)}catch{return}
  if(event.nativeEvent.url && !['https://darbi.local/','https://darbi.local','about:blank'].includes(event.nativeEvent.url))return;
  if(!m||m.action!=='api'||typeof m.id!=='string'||m.id.length>60)return;
  const allowed=/^\/(?:auth\/(?:request|verify)|logout|customer\/(?:profile|referral|rewards|trips|bookings(?:\/\d+\/(?:tracking|cancel))?|ratings(?:\/\d+)?)|notifications(?:\/(?:sync|read))?|chats(?:\/\d+)?|support(?:\/\d+)?|message-image\/\d+|ratings\/\d+\/report)$/;
  if(!local||typeof m.path!=='string'||!allowed.test(m.path)||!['GET','POST'].includes(m.method)||typeof m.token!=='string'||m.token.length>128){send(m.id,{error:'خادم الاختبار غير متصل. شغّل وضع التطوير المحلي.'});return;}
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
  try{const r=await fetch('http://127.0.0.1:8765/api'+m.path,{method:m.method,headers:{'Content-Type':'application/json',...(m.token?{Authorization:'Bearer '+m.token}:{})},...(m.method==='POST'?{body:JSON.stringify(m.body||{})}:{}),signal:controller.signal});send(m.id,{status:r.status,data:await r.json()});}catch{send(m.id,{error:'تعذر الاتصال بالخادم المحلي'});}finally{clearTimeout(timer)}
 }
 return <SafeAreaProvider><SafeAreaView style={{flex:1,backgroundColor:'#003E47'}}><StatusBar barStyle="light-content" backgroundColor="#003E47"/><WebView ref={web} source={{html:HTML,baseUrl:'https://darbi.local/'}} originWhitelist={['https://darbi.local','about:blank']} onShouldStartLoadWithRequest={r=>['about:blank','https://darbi.local/','https://darbi.local'].includes(r.url)} onMessage={onMessage} javaScriptEnabled domStorageEnabled={false} mixedContentMode="never" allowFileAccess={false} allowUniversalAccessFromFileURLs={false} setSupportMultipleWindows={false} style={{flex:1,backgroundColor:'#F5F7F7'}}/></SafeAreaView></SafeAreaProvider>;
}
