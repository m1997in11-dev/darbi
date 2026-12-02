import React,{useRef,useEffect} from 'react';
import {StatusBar,AppState} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import {WebView} from 'react-native-webview';
import * as ImagePicker from 'expo-image-picker';
import * as Location from 'expo-location';
import HTML from './src/bundle';
export default function App(){
 const web=useRef(null), busy=useRef(false);
 useEffect(()=>{const sub=AppState.addEventListener('change',status=>{if(status!=='active')web.current?.injectJavaScript('window.darbiBackground?.();true;')});return ()=>sub.remove()},[]);
 const localServer=process.env.EXPO_PUBLIC_DARBI_LOCAL_SERVER==='1';
 const appHTML=HTML.replace('/*SERVER_MODE*/','true');
 const send=(id,payload)=>web.current?.injectJavaScript(`window.nativeResult(${JSON.stringify(id)},${JSON.stringify(payload)});true;`);
 async function onMessage(event){
  let msg;try{msg=JSON.parse(event.nativeEvent.data);}catch{return;}
  if(event.nativeEvent.url && !['https://darbi.local/','https://darbi.local','about:blank'].includes(event.nativeEvent.url))return;
  if(!msg||typeof msg.id!=='string'||msg.id.length>60||!['photo','gps','api'].includes(msg.action))return;
  if(msg.action==='api'){
   if(!localServer||typeof msg.path!=='string'||!['/auth/request','/auth/verify','/me','/logout','/registration','/vehicles','/online','/location','/trips','/notifications','/notifications/sync','/notifications/read','/chats','/support','/finance','/finance/payouts','/ratings'].includes(msg.path)&&!/^\/(?:trips\/\d+\/(?:start|finish|cancel)|trips\/\d+\/tracking(?:\/(?:start|update|stop))?|bookings\/\d+\/(?:board|no-show)|(?:chats|support|message-image|ratings)\/\d+|ratings\/\d+\/report)$/.test(msg.path)||!['GET','POST'].includes(msg.method)||typeof msg.token!=='string'||msg.token.length>128){send(msg.id,{error:'طلب غير مسموح'});return;}
   const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),20000);
   try{const response=await fetch('http://127.0.0.1:8765/api'+msg.path,{method:msg.method,headers:{'Content-Type':'application/json',...(msg.token?{Authorization:'Bearer '+msg.token}:{})},...(msg.method==='POST'?{body:JSON.stringify(msg.body||{})}:{}),signal:controller.signal});send(msg.id,{status:response.status,data:await response.json()});}
   catch{send(msg.id,{error:'تعذر الاتصال بخادم الاختبار المحلي. تحقق من تشغيل الخادم و adb reverse.'});}finally{clearTimeout(timeout);}return;
  }
  if(busy.current){send(msg.id,{error:'انتظر انتهاء العملية الحالية.'});return;}
  busy.current=true;
  try{
   if(msg.action==='photo'){
    const opt={mediaTypes:['images'],allowsEditing:false,base64:true,quality:0.35};
    let r;
    if(msg.camera){const p=await ImagePicker.requestCameraPermissionsAsync();if(!p.granted)throw Error('لم يتم السماح بالكاميرا.');r=await ImagePicker.launchCameraAsync(opt);}
    else r=await ImagePicker.launchImageLibraryAsync(opt);
    if(r.canceled){send(msg.id,{canceled:true});return;}
    const asset=r.assets[0];if(!asset.base64)throw Error('تعذر قراءة الصورة.');
    const mime=['image/png','image/jpeg','image/webp'].includes(asset.mimeType)?asset.mimeType:'image/jpeg';
    send(msg.id,{image:`data:${mime};base64,${asset.base64}`});
   }else{
    const p=await Location.requestForegroundPermissionsAsync();if(!p.granted)throw Error('لم يتم السماح بالموقع.');
    const loc=await Location.getCurrentPositionAsync({accuracy:Location.Accuracy.Balanced});
    send(msg.id,{lat:loc.coords.latitude,lng:loc.coords.longitude,accuracy:loc.coords.accuracy});
   }
  }catch(e){send(msg.id,{error:e.message||'تعذر تنفيذ الطلب.'});}finally{busy.current=false;}
 }
 return <SafeAreaProvider><SafeAreaView style={{flex:1,backgroundColor:'#003E47'}}><StatusBar barStyle="light-content" backgroundColor="#003E47"/><WebView ref={web} source={{html:appHTML,baseUrl:'https://darbi.local/'}} originWhitelist={['https://darbi.local','about:blank']} onShouldStartLoadWithRequest={r=>r.url==='about:blank'||r.url==='https://darbi.local/'||r.url==='https://darbi.local'} onMessage={onMessage} javaScriptEnabled domStorageEnabled={false} mixedContentMode="never" allowFileAccess={false} allowUniversalAccessFromFileURLs={false} setSupportMultipleWindows={false} style={{flex:1,backgroundColor:'#F5F7F7'}}/></SafeAreaView></SafeAreaProvider>;
}
