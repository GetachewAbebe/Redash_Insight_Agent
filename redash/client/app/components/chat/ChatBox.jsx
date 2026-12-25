import React,{ useEffect, useRef, useState} from 'react'
import redashpng from "@/assets/images/favicon-96x96.png";
import './chatbox.less'
import Chat from '@/services/chat';
import DataSource from '@/services/data-source';
import { IoCopy } from "react-icons/io5";
import { FaCheck } from "react-icons/fa6";
import SyntaxHighlighter from 'react-syntax-highlighter';
import { docco } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import copy from 'copy-to-clipboard';
import ResultView from './ResultView';
import getErrorMessage from './getErrorMessage';
import splitAnswerParts from './splitAnswerParts';
import suggestQuestions from './suggestQuestions';

const MAX_HISTORY = 3;


export default function ChatBox() {
  const [input, setInput] = useState("")
  const [open, setOpen] = useState(false);
  const [copiedStates, setCopiedStates] = useState({});
  const [chatHistory, setChatHistory] = useState([]);
  const [waiting, setWaiting] = useState(false);
  const [dataSources, setDataSources] = useState([]);
  const [dataSourceId, setDataSourceId] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const endOfChat = useRef(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    DataSource.query()
      .then((all) => {
        const usable = all.filter((source) => source.syntax === "sql" && !source.view_only);
        setDataSources(usable);
        setDataSourceId((current) => current || (usable.length > 0 ? usable[0].id : null));
      })
      .catch(() => setDataSources([]));
  }, [open]);

  useEffect(() => {
    let isCurrent = true;
    setSuggestions([]);
    if (dataSourceId) {
      DataSource.fetchSchema({ id: dataSourceId })
        .then((schema) => isCurrent && setSuggestions(suggestQuestions(schema)))
        .catch(() => {}); // The chat works without suggestions.
    }
    return () => {
      isCurrent = false;
    };
  }, [dataSourceId]);

  useEffect(() => {
    if (endOfChat.current) {
      endOfChat.current.scrollIntoView({ block: "nearest" });
    }
  }, [chatHistory, waiting]);

  const handler = (event) => {
    if (event.keyCode === 13) {      
      ask(input);
    }
  };

  async function ask(text) {
    const question = text.trim();
    if (question === "" || waiting) {
      return;
    }
    setChatHistory((history) => [...history, { sender: "user", text: question }]);
    setInput("");
    setWaiting(true);
    const earlier = chatHistory
      .filter((chat) => chat.sql && chat.dataSourceId === dataSourceId)
      .slice(-MAX_HISTORY)
      .map((chat) => ({ question: chat.question, sql: chat.sql }));
    let reply;
    try {
      const { answer, ...result } = await Chat.ask(question, dataSourceId, earlier);
      reply = { sender: "bot", text: answer, question, dataSourceId, ...result };
    } catch (error) {
      reply = { sender: "bot", text: getErrorMessage(error) };
    }
    setChatHistory((history) => [...history, reply]);
    setWaiting(false);
  }

  const getParts = (chat) => {
    const parts = splitAnswerParts(chat.text);
    return chat.sql ? [...parts, { type: "code", language: "sql", content: chat.sql }] : parts;
  };

  const handleCopy = (content) => {
    copy(content);
    const updatedCopiedStates = { ...copiedStates };
    updatedCopiedStates[content] = true;
    setCopiedStates(updatedCopiedStates);

    setTimeout(() => {
      const revertedCopiedStates = { ...copiedStates };
      revertedCopiedStates[content] = false;
      setCopiedStates(revertedCopiedStates);
    }, 2000); // Change the duration (in milliseconds) as needed
  };

  return (
    <>
      {open?
      <div className='chatcontainer'>
        <div>
            <div className='headbox'>
              {/* eslint-disable-next-line jsx-a11y/no-onchange */}
              <select
                aria-label="Data source"
                value={dataSourceId || ""}
                onChange={(e) => setDataSourceId(Number(e.target.value) || null)}
              >
                <option value="">General SQL help</option>
                {dataSources.map((source) => (
                  <option key={source.id} value={source.id}>{source.name}</option>
                ))}
              </select>
              <p>Ask your data</p>
            </div>

            <div className='chatbox'>
              {chatHistory.length === 0 && suggestions.length > 0 && (
                <div className="chat-suggestions">
                  <p>Try asking:</p>
                  {suggestions.map((suggestion) => (
                    <button key={suggestion} type="button" className="chat-button" onClick={() => ask(suggestion)}>
                      {suggestion}
                    </button>
                  ))}
                </div>
              )}
              {chatHistory.map((chat, index) => (
                <div key={index} className="chatcontain">
                  {chat.sender === "user" ? (
                    <div className="user">
                      <div className="">
                        <p className="parauser">{chat?.text}</p>
                      </div>
                    </div>
                  ) : (
                    <div className='ai'>
                      <div className="">
                        {chat?.text && (
                          <div>
                            {getParts(chat).map((part, partIndex) => (
                              <React.Fragment key={partIndex}>
                                {part.type === 'code' ? (
                                  <div className="">
                                    <div className='chat-head'>
                                        <div className='copy' onClick={() => handleCopy(part.content)}>
                                          {copiedStates[part.content] ? (
                                            <FaCheck className='check'/>
                                          ) : (
                                            <IoCopy className='copyicon'/>
                                          )}
                                        </div>
                                        <div className=''>
                                          {part.language}
                                        </div>                            
                                    </div>
                                    <SyntaxHighlighter
                                      language={part.language}
                                      style={docco}
                                      className='x-container'
                                      customStyle={{
                                        fontSize: '14px',
                                        lineHeight: '1.5',
                                        maxWidth: '100%',
                                        wordBreak: 'break-word',
                                        overflowWrap: 'break-word',
                                        whiteSpace: 'pre-wrap',
                                        overflow: 'auto'
                                      }}
                                    >
                                      {part.content}
                                    </SyntaxHighlighter>
                                  </div>
                                ) : (
                                  <p>{part.content}</p>
                                )}
                              </React.Fragment>
                            ))}
                            {chat.rows && chat.rows.length > 0 && (
                              <ResultView
                                question={chat.question}
                                sql={chat.sql}
                                dataSourceId={chat.dataSourceId}
                                columns={chat.columns}
                                rows={chat.rows}
                                rowCount={chat.row_count}
                              />
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              ))}
              {waiting && (
                <div className="chatcontain" role="status">
                  <div className="ai">Thinking…</div>
                </div>
              )}
              <div ref={endOfChat} />
            </div>

            <div className='inputbox'>        
              <input             
                  className="input"    
                  type="text"
                  value={input}
                  placeholder="Type your message…"
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => handler(e)}
              />
            </div>
        </div>
      </div>
      :null}

      <div className='iconbox' onClick={()=>setOpen(!open)}>
         <img alt="charimage" src={redashpng} className="icon" />
      </div>     
    </>
  )
}
